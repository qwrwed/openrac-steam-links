# OpenRAC Install Links (Decky plugin)

Makes the **Install** buttons on [openrac.dev](https://openrac.dev/) work in Steam's built-in browser on SteamOS Game Mode.

Steam's browser can't open `openrac://` links, so pressing Install shows an error page. This [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) plugin catches those links and hands them to the [OpenRAC](https://github.com/OpenRAC/OpenRAC) launcher, which then shows its "Install mods" dialog.

## Contents

- [OpenRAC Install Links (Decky plugin)](#openrac-install-links-decky-plugin)
  - [Contents](#contents)
  - [Requirements](#requirements)
  - [Installation](#installation)
    - [From ZIP file](#from-zip-file)
    - [From URL](#from-url)
  - [Usage](#usage)
  - [Behaviour](#behaviour)
  - [Logs](#logs)


## Requirements

- Install [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader).
- In Decky's settings (the gear in the Quick Access menu), turn on **General › Developer mode**.
- In OpenRAC, press **Settings › Steam › Add to Steam**.

## Installation

### From ZIP file

1. On the Steam Deck, download `openrac-install-links.zip` from the [latest release](https://github.com/qwrwed/openrac-steam-links/releases/latest).
2. In Decky's settings, open **Developer**.
3. Next to **Install Plugin from ZIP File**, press **Browse**.
4. Pick the file you downloaded.
5. Press **Install**.

### From URL

1. In Decky's settings, open **Developer**.
2. In the **Install Plugin from URL** box, enter `https://github.com/qwrwed/openrac-steam-links/releases/latest/download/openrac-install-links.zip`
3. Press **Install** next to the box.
4. Press **Install** again.

## Usage

1. In OpenRAC, open the **Mods** tab.
2. Pick the game in the list on the left.
3. Under **Get mods**, press **Open the mod hub**. The mod list on openrac.dev opens.
4. On a mod, press **Install**. Steam's browser closes and OpenRAC shows its "Install mods" dialog.
5. Check that the game named at the top of the dialog is the one you want.

The plugin's panel in the Quick Access menu shows:

- an on/off switch;
- the last few links it handled;
- a message if OpenRAC still needs setting up.

## Behaviour

1. Watches the pages open in Steam's browser, through the debugging port Decky Loader opens (`127.0.0.1:8080`).
2. On openrac.dev pages only:
   - catches the `openrac://` link before Steam shows its error page;
   - removes "Valve Steam" from the user agent the page sees, because the site shows a copy-the-link box instead of opening the link when it detects Steam's browser.
3. Starts the OpenRAC launcher through its Steam entry if it isn't running.
4. Runs the launcher's own `openrac://` handler (`~/.local/share/applications/dev.openrac.launcher.desktop`) with the link.
5. Closes Steam's browser, so the launcher's dialog is on top.

The same link pressed again within 15 seconds is ignored.

## Logs

If an Install link doesn't open in OpenRAC, check the plugin's log in `~/homebrew/logs/openrac-install-links/`.
