# Gesture

Control your Mac with hand gestures, using only its webcam. Change the volume, skip
songs, switch tabs and more without touching anything.

**Inspired by [BMW iDrive 7](https://en.wikipedia.org/wiki/IDrive) gesture control**, where
you circle a finger in the air to turn up the music. This is a personal project and is not
affiliated with BMW.

<p align="center"><img src="docs/images/settings.png" width="420" alt="The settings window, where each gesture can be given an action"></p>

## Gestures

| | Gesture | What it does |
|---|---|---|
| <img src="docs/images/spin.png" width="44" alt=""> | **Circle** your index finger clockwise or counterclockwise | Volume up or down |
| <img src="docs/images/flick.png" width="44" alt=""> | **Flick** a fist the way its thumb points, right or left | Next or previous song |
| <img src="docs/images/pinch.png" width="44" alt=""> | **Pinch and drag** right or left, then let go | Next or previous tab |
| <img src="docs/images/three.png" width="44" alt=""> | Hold up **three fingers** | Open Claude in Google Chrome |
| <img src="docs/images/fist.png" width="44" alt=""> | Hold a **fist** with your thumb tucked in | Play or pause |
| <img src="docs/images/snap.png" width="44" alt=""> | **Snap** your fingers | Switch to the last app you used, like Command-Tab |
| <img src="docs/images/peace.png" width="44" alt=""> | Hold a **peace sign** with your fingers spread | Pause or resume gestures |

You can change what each one does in the settings.

## Install

**You need:**

- A Mac with Apple silicon (M1 or newer). The hand tracker does not support Intel Macs.
- macOS 13 or newer. Gesture was built and tested on an M1 MacBook Pro with macOS 26.
- A webcam, about 300 MB of free space, and internet while installing.

You do not need to know how to code. You paste a few commands into Terminal once, and after
that Gesture opens like any other app.

### 1. Open Terminal

Press **Command-Space**, type `Terminal` and press Return. Paste each command below and press
Return, waiting for one to finish before starting the next.

### 2. Get Apple's Command Line Tools

```
xcode-select --install
```

Click **Install** in the window that appears and wait for it to finish. If it says the tools
are already installed, go on to the next step.

### 3. Get uv

[uv](https://docs.astral.sh/uv/) downloads Python and everything else Gesture needs.

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then **close Terminal and open it again**, so it can find uv. If you use Homebrew, you can run
`brew install uv` instead.

### 4. Install Gesture

```
git clone https://github.com/HeEric2007/gesture.git ~/gesture
cd ~/gesture
uv run python -m gesture.install
```

It is done when you see `Installed /Applications/Gesture.app`.

### 5. Open it and allow two permissions

Open **Gesture** from Applications or Spotlight. The first start takes a little longer. A hand
appears in the menu bar at the top right of your screen.

macOS asks for two permissions. Allow both for Gesture in **System Settings > Privacy &
Security**:

| Permission | Why Gesture needs it |
|---|---|
| **Camera** | To see your hand |
| **Accessibility** | To press the song and tab keys for you |

Then click the hand, choose **Quit Gesture**, and open it again.

### 6. Try it

Click the hand and choose **Show Camera**. Hold your whole hand in view, point your index finger
up and draw circles in the air. The volume should change.

### If something goes wrong

| Problem | What to do |
|---|---|
| `uv: command not found` | Close Terminal, open it again and repeat step 4 |
| `destination path already exists` | You already downloaded it, so skip the `git clone` line |
| `Quit Gesture from its menu bar icon first` | Click the hand, choose **Quit Gesture** and try again |
| The volume works, but songs and tabs do not | Turn on Gesture under **Accessibility**, then quit and reopen it |
| There is no camera picture | Turn on Gesture under **Camera**, then quit and reopen it |

### Update or remove

Quit Gesture first. To update:

```
cd ~/gesture
git pull
uv run python -m gesture.install
```

To remove the app:

```
cd ~/gesture
uv run python -m gesture.install --remove
```

Your settings are kept in case you come back. You can then delete the `gesture` folder in your
home folder.

## Use

Gesture lives in the menu bar. The icon shows what it is doing:

| Icon | Meaning |
|---|---|
| <img src="docs/images/menubar-on.png" height="26" alt="Filled hand, green dot"> | On |
| <img src="docs/images/menubar-action.png" height="26" alt="Filled hand, green dot, Next song"> | A gesture just did something |
| <img src="docs/images/menubar-paused.png" height="26" alt="Outlined hand, orange dot"> | Paused: only the peace sign works |
| <img src="docs/images/menubar-off.png" height="26" alt="Crossed-out hand"> | Off: the camera is off too |
| <img src="docs/images/menubar-problem.png" height="26" alt="Crossed-out hand, red dot"> | Stopped by a problem: choose **What Happened…** |

Click it to turn Gesture off, pause it, open the settings, or see the camera. To start Gesture
by itself when you log in, turn on **Open at login** in the settings.

**Tips**

- Sit facing a light, with your whole hand in view. Too close, and the camera cuts it off.
- Open your fingers after each drag. One pinch switches one tab.
- Tabs switch in the app you are using, so click your browser first.
- If a gesture does not work, choose **Show Camera** to see what Gesture sees.

## How it works

**1. The camera takes about 30 pictures a second.** Each one is mirrored, so moving your hand
right moves it right on screen.

**2. Gesture finds your hand.** Google's [MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
marks 21 points on it: the wrist, and four for each finger.

**3. The points become a gesture.** Gesture looks at which fingers are straight, how they move,
and how fast. It measures in palm lengths instead of pixels, so sitting closer or further
away makes no difference.

| What the camera window shows | How Gesture recognizes it |
|---|---|
| <img src="docs/images/see-circle.png" width="300" alt="A pointing hand with a green ring around the fingertip"> | **Circle:** it fits a circle to the path of your fingertip. The ring fills as you start and turns green once you control the volume. |
| <img src="docs/images/see-flick.png" width="300" alt="A fist with the thumb out and an arrow"> | **Flick:** an arrow shows which way your thumb points. Only a quick move that way counts, so bringing your hand back does nothing. |
| <img src="docs/images/see-pinch.png" width="300" alt="A pinching hand with arrows on both sides"> | **Pinch and drag:** the drag starts when your fingertips touch and ends when they part, so moving your open hand never counts. |
| <img src="docs/images/see-snap.png" width="300" alt="A hand about to snap, with a ring around the middle fingertip"> | **Snap:** your thumb and middle finger press together, then the middle finger shoots down to your palm in less than a fifth of a second. It is seen, not heard, so there is no microphone. |
| <img src="docs/images/see-hold.png" width="300" alt="Three raised fingers with a ring filling up"> | **Held shapes:** the ring fills while you hold still. Holding for a moment keeps passing hand shapes from doing anything. |

**4. Your Mac does the rest.** Gesture sets the volume directly, and presses the same play,
song and tab keys you would.

A hand is often blurred or misread for a moment, so Gesture never trusts a single picture. It
compares several in a row before it acts.

## Privacy

Everything happens on your Mac. Camera pictures are never saved or sent anywhere. Turning
Gesture off turns the camera off.

## For developers

```
uv run pytest                          # run the tests
uv run python -m gesture               # run without installing
uv run python -m gesture --camera 1    # use another camera
uv run python -m gesture --record      # save hand positions for tuning
uv run python -m gesture.check         # check that Python can control macOS
uv run python docs/make_images.py      # redraw the pictures above
```

Run from Terminal, Gesture uses the permissions of Terminal instead. Quit the app first, since
only one copy can run.

`--record` saves the 21 points of each picture, never the picture itself, to `recordings/`
when you quit. Git ignores that folder, and you can delete it at any time.

Settings are kept in `~/Library/Application Support/Gesture/settings.json`.
