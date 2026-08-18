# Snake Graph Search

This project runs an AI Snake game on a 10×10 grid. It focuses on two graph algorithms:

- BFS finds a shortest path to the food.
- A Hamiltonian-path search provides a safe long-game strategy.

## Install

Python 3.10 or newer is required.

```powershell
py -3.10 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run the desktop game

```powershell
python main.py
```

Useful options:

```text
-m human       Play manually (W/A/S/D)
-m graph       Graph Search agent (default)
-f 150         Move every 150 milliseconds
-g             Show grid lines
-s 42          Use a reproducible food seed
-b 100         Run a 100-round benchmark
```

Press `Esc` to quit, `Space` to pause, and `R` to restart.

## Run the local dashboard

```powershell
python dashboard.py
```

The command starts a local dashboard at <http://127.0.0.1:8765> and opens it in the default browser. The browser canvas displays the 10×10 game while Python advances the Graph Search agent through a small local HTTP API.

## How the agent chooses a move

1. When the snake is long enough, it searches for a Hamiltonian path to its tail and follows the resulting cycle.
2. Otherwise it uses BFS to find the shortest path to food.
3. It simulates eating the food on a copy of the snake and only commits if the head can still reach the tail.
4. If eating is unsafe, it follows a longer path toward the tail, or moves away from the food as a last resort.
