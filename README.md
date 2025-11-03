# THIS IS THE BEST GAME EVER!!!!!!!!!!!!!!!!!!! HAUNTED SPOT :

## How to build/clone the project

You will need to have python and pip installed on your computer:
https://www.python.org/downloads/

### After that clone the repo: 
Into a Powershell on Windows or a terminal on Linux
```bash
git clone https://github.com/LeLaboDuGame/Haunted-Spot
cd ./Haunted-Spot
```

### Activate the virtual environement:
#### On Windows:
```powershell
./.venv/Scripts/activate
```
#### On Linux:
```bash
source ./.venv/bin/activate
```

### Install requirement:
`pip install -r requirement.txt`

You now have everything!


<br/>
<br/>

# Explaination of Foundry:
Foundry is a python program that help you to create rooms/map by adding tiles on a grid

## HOW TO START ? :
### First you need to create your own palette of tiles:
For that create a new json file or edit the file into the directory: `./foundry/palettes/`

<br/>

An exemple of what a palette should look:
```json
{
  "size": 64,
  "tiles": [
    {
      "id": 0, 
      "file": "./ressources/textures/tiles/Void.png",
      "orient": 0
    },
    {
      "id": 1,
      "file": "./ressources/textures/tiles/TiledStone.png",
      "orient": 0
    },
    {
      "id": 2,
      "file": "./ressources/textures/tiles/Watter.png",
      "orient": 0
    }
  ]
}
```
<br/>

 - ### Size:
The size of one tile in pixel. If the image is bigger or smaller it will be resized by a square of 'size' pixels
- ### IDs:
IDs represent the type of the tile: Basicaly `id=0` represent an empty tile (a void tile).<br/>
But it can be wathever. For exemple id=1 can represent a wall or watter or a door.<br/>
It is important to respect a paterne in IDs for the programming part. Because it will represent what the tile do (as I sayed a wall is a wall not watter)  

- ### File:

The file of the image tile

- ### Orient:

The orientation of the tile in degree.
`orient=0` dont rotate the tile.

---

# NOW HOW TO USE IT ?!:
## Before run it it
#### Edit into the file at the end where you see foundry = Foundry(...) by: <br/>
 - `grid_size` -> Tuple of grid size tile (You dont care about that if you want to edit a room)<br/>
- `screen_size` -> The screen size in pixel (Let it by default I think it is ok or scale it if you want. That's dont change the room anyway. It's just for you)<br/>
- `saving_folder` -> The path where the room is or where the file you want to edit is<br/>

## Run it:
#### Run the script:
Follow everything<br/>
And you're good !

## Shortcut:
- `MOUSE WHEEL BTN` -> Move the view<br/>
- `MOUSE WHEEL` -> Zoom/Unzoom<br/>
- `'M' KEY BUTTON` -> Save<br/>
