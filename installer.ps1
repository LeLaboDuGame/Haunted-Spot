git clone https://github.com/LeLaboDuGame/PyReverb
echo "PyReverb installed!"
./.venv/Scripts/activate
python.exe -m pip install --upgrade pip
echo "Installing requirements..."
pip install -r ./PyReverb/requirements.txt
echo "Adding PyReverb to the venv..."
pip install -e ./PyReverb

echo "Completed!"
continue
