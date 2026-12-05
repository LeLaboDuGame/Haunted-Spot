"""
Thread-safety patches for PyReverb syncing.

1. Server side: install_thread_safe_sync_vars() (below)
2. Client side: install_ordered_client_sync() (at the end of this file)

Why the server patch exists
---------------
On the server, SyncVars are written from many threads at once:
  - the network event thread (every `compute_server(...)` call from a client),
  - one AI thread per Ghost, one collision thread per ROItem,
  - `threading.Timer` callbacks (hide item),
while the main loop calls `ReverbManager.server_sync()` 60 times per second.

PyReverb tracks changed SyncVars in `ReverbObject._modified_sync_vars`. `get_sync_vars()` iterates
that dict and then resets it, with no lock. If another thread modifies a SyncVar that is not yet
in the dict *during* that iteration, Python raises:

    RuntimeError: dictionary changed size during iteration

That error escapes `server_sync()`, which ends the server's main loop: the server process dies and
every player is disconnected mid-match. A stress test reproduced it thousands of times under load.

The fix: serialize "mark a SyncVar as modified" and "collect the modified SyncVars" behind one lock.

Usage
-----
- `install_thread_safe_sync_vars()` is called once by the server at startup.
- Gameplay code can also hold `SYNC_VARS_LOCK` around several SyncVar writes that must reach the
  clients together (see `Human.take_damage`): while the lock is held, `server_sync()` cannot pack
  the object, so clients never see a half-applied state.
"""

import threading
import traceback

from pyreverb.reverb import ReverbObject, ReverbManager
from pyreverb.reverb_kernel import client_event_registry

# Reentrant: a thread already holding the lock (e.g. inside Human.take_damage) can still write SyncVars,
# and every write re-acquires the lock in `_on_sv_modified` below.
SYNC_VARS_LOCK = threading.RLock()

_installed = False


def install_thread_safe_sync_vars():
    """
    Wrap ReverbObject's change tracking with SYNC_VARS_LOCK.
    Safe to call more than once (the patch is only applied the first time).
    """
    global _installed
    if _installed:
        return
    _installed = True

    original_on_sv_modified = ReverbObject._on_sv_modified
    original_get_sync_vars = ReverbObject.get_sync_vars

    def locked_on_sv_modified(self, name, sv):
        # Writer side: runs inside SyncVar.value's setter, on whatever thread changed the value.
        with SYNC_VARS_LOCK:
            original_on_sv_modified(self, name, sv)

    def locked_get_sync_vars(self, *args, **kwargs):
        # Reader side: iterating + resetting `_modified_sync_vars` is now atomic for the writers above.
        with SYNC_VARS_LOCK:
            return original_get_sync_vars(self, *args, **kwargs)

    # Patch the class (not instances): the per-SyncVar callbacks registered in ReverbObject.__init__
    # look up `self._on_sv_modified` at call time, so existing and future objects all use the locked version.
    ReverbObject._on_sv_modified = locked_on_sv_modified
    ReverbObject.get_sync_vars = locked_get_sync_vars


# =====================================================================================================
# CLIENT SIDE: apply server_sync packets in order
# =====================================================================================================
#
# Why this exists
# ---------------
# PyReverb's client `listen()` thread hands EVERY incoming packet to `client_event_registry.trigger()`,
# which runs each handler in a brand-new thread. Two `server_sync` packets that arrive close together are
# therefore applied in parallel and in random order.
#
# That breaks object creation. The server sends an object's creation data (`type`, `init_args`) only ONCE,
# in the first sync after it spawns. Every later sync contains only `{"sync_vars": ...}` for it. If a later
# packet is applied before the one that creates the object, PyReverb's `on_server_sync` raises
# `ValueError: The ro_data doesnt contain "type"` and ABORTS THE REST OF THAT PACKET. Any objects that packet
# was supposed to create are lost for good. Every following packet then fails on the same missing object,
# so the client stops updating entirely: the local player never exists and the screen stays black.
#
# Reproduced with a real server + 2 headless clients: the server sends two creation packets ~1 ms apart at
# game start (stairs, then players). The players' packet was applied first, failed on a not-yet-created
# coffin, and both players were never created.
#
# The fix
# -------
# 1. `server_sync` and `remove_ro` are applied synchronously, in arrival order, on the listen thread.
#    This is cheap: creating an object is quick, and its heavy setup (`on_init_from_client`) still runs in
#    its own thread (started by `ReverbManager.add_new_reverb_object`).
# 2. Each object entry in a packet is applied on its own, so one bad entry is skipped instead of aborting
#    the whole packet. Handler errors are printed but never reach `listen()`, which would otherwise
#    disconnect the client.

ORDERED_CLIENT_EVENTS = ("server_sync", "remove_ro")

_client_installed = False


def install_ordered_client_sync():
    """
    Make the client apply server_sync / remove_ro packets one at a time, in arrival order.
    Safe to call more than once (the patch is only applied the first time).
    """
    global _client_installed
    if _client_installed:
        return
    _client_installed = True

    # --- 1. Apply each object entry on its own -----------------------------------------------------------
    original_on_server_sync = ReverbManager.on_server_sync
    reported_unknown_uids: set[str] = set()

    def tolerant_on_server_sync(sock, ros: dict, *args):
        for uid, ro_data in ros.items():
            try:
                # Reuse PyReverb's own logic (create if unknown, then sync), one object at a time.
                original_on_server_sync(sock, {uid: ro_data}, *args)
            except Exception:
                if "type" in ro_data:
                    # A creation failed: this is a real bug (e.g. constructor/init_args mismatch), show it.
                    print(f"[SYNC] Could not create {ro_data.get('type')} uid={uid}:")
                    traceback.print_exc()
                elif uid not in reported_unknown_uids:
                    # Values for an object this client doesn't have (already removed, or its creation failed).
                    # Skip it and keep applying the rest of the packet. Report once per uid to avoid spam.
                    reported_unknown_uids.add(uid)
                    print(f"[SYNC] Skipping updates for unknown object uid={uid}")

    # Swap PyReverb's handler for the tolerant one (other server_sync handlers are kept as they are).
    handlers = client_event_registry._events.get("server_sync", [])
    client_event_registry._events["server_sync"] = [
        tolerant_on_server_sync if handler is original_on_server_sync else handler for handler in handlers
    ]

    # --- 2. Run ordered events on the listen thread ------------------------------------------------------
    original_trigger = client_event_registry.trigger

    def ordered_trigger(event_name, sock, *args, threading_event=True):
        if event_name not in ORDERED_CLIENT_EVENTS:
            return original_trigger(event_name, sock, *args, threading_event=threading_event)

        # Called from listen(): run the handlers right here, one packet after the other.
        for handler in list(client_event_registry._events.get(event_name, [])):
            try:
                handler(sock, *args)
            except Exception:
                # Never let a handler error escape: listen() would treat it as fatal and disconnect.
                print(f"[SYNC] Error while handling '{event_name}':")
                traceback.print_exc()

    client_event_registry.trigger = ordered_trigger
