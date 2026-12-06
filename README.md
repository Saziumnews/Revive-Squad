# ReviveSquad

An expanded fork of [OpenSquad](https://github.com/8-bitHacc/OpenSquad) — an experimental [Squad Busters](https://squadbusters.supercell.com/) private server (v1.1516.1) written in Python, adding persistent progression, shop purchases, reward claiming, dynamic map rotation, battle end simulation, and PyNaCl-based cryptography.

![Screenshot](image-2.png)

## What's Working?
- Home screen with persistent account data
- Account creation & loading from SQLite
- Setting player name
- Persistent characters, emotes, currencies, trophies, and EXP tokens
- Shop offers with purchase tracking & one-time offer limits
- Reward / milestone claiming (`LogicClaimRewardCommand`)
- Dynamic Grasslands & Desert map/modifier rotation
- Battle simulation with `BattleEndMessage` (`28855`) and post-match rewards

---

## Changes Compared to OpenSquad

### 1. Database & Persistent Progression
- **`Classes/DataBase/SQLiteManager.py`**
  - Switched from `threading.Lock` to `threading.RLock` and exposed a shared global `db` instance.
  - Added two new SQLite tables alongside `playerTable`:
    - `characters` (`accountToken`, `character_id`, `skin`, `pts`, `lvl`, `ab`, `used`) with `addCharacter()`, `getPlayerCharacters()`, and `updateCharacter()`.
    - `emotes` (`accountToken`, `emote_id`, `used`) with `addEmote()`, `getPlayerEmotes()`, `updateEmote()`, and `equipEmote()`.
  - Added unified currency/resource helpers (`_getResourceValue`, `_setResourceValue`, `_addResourceValue`) for:
    - Gems / Crystals (ID `0`): `getCrystals`, `setCrystals`, `addCrystals`
    - Power Points (ID `1`): `getPowerPoints`, `setPowerPoints`, `addPowerPoints`
    - Rerolls (ID `3`): `getRerolls`, `setRerolls`, `addRerolls`
    - Credits (ID `5`): `getCredits`, `setCredits`, `addCredits`
    - Coins / Gold (ID `14`): `getCoins`, `setCoins`, `addCoins`
  - Fixed `updateEntry()` bug (`enumerate(list)` -> `enumerate(item)`), added automatic row insertion when an `accountToken` does not yet exist, and hardened `getEntry()` / `incrementID()` against empty query results.
- **`Classes/Instances/PlayerInstance.py`**
  - Refactored class-level shared attributes into per-instance fields inside `__init__`.
  - Updated default starting resources: Gems (`0`: `0`), Power Points (`1`: `5000`), Coins (`14`: `2000`), Credits (`5`: `50`).
  - Added `claimed_rewards`, `purchased_offers`, and `trophy_milestones` fields plus `get_resource()`, `set_resource()`, `get_coins()`, and `set_coins()` helpers.
  - Updated `createDataEntry()` and `loadInstance()` to persist and restore full player state (`expTokens`, `trophies`, `resources`, `members`, `skins`, `emotes`, `quests`, `claimed_rewards`, `purchased_offers`, `trophy_milestones`).

### 2. Battle Simulation & Match End
- **`Classes/Protocol/Messages/Server/BattleEndMessage.py`** *(new)*
  - Implemented packet `28855` (`BattleEndMessage`, decoded by `sub_91ed70` in `libg.so`), encoding player count, battle result status, per-player rank (`1..10`), bitmask flags (`0x01` stats present, `0x02` local player, `0x04` survived, `0x08` streak), gems collected, and squad size.
  - Added `create_match_result()` to generate a full 10-player match summary.
- **`Classes/Logic/BattleManager.py`** *(new)*
  - Added `BattleManager` to run a simulated battle timer (`BATTLE_DURATION = 15` seconds) and finalize matches via `end_battle()`.
  - Computes post-battle rewards by rank/gems:
    - Trophies: `1st: +10`, `2nd: +7`, `3rd: +5`, `4th: +3`, `5th: +1`, `6th–10th: 0`
    - EXP League Tokens: `1st: +100`, `2nd–3rd: +60`, `4th–5th: +40`, `6th–10th: +20`
    - Coins: `max(20, gems * 2)`
  - Saves updated `trophies`, `expTokens`, and `coins` to SQLite and sends `BattleEndMessage` (`28855`) to the client.
- **`Classes/Protocol/Messages/Client/CreatePartyMessage.py`**
  - Hooked `CreatePartyMessage` (`14718`) to start battle simulation via `BattleManager.start_battle(receiver)`.

### 3. Dynamic Map Rotation
- **`Classes/Logic/MapRotation.py`** *(new)*
  - Replaced the static hardcoded map/mode hex payload in `OwnHomeDataMessage` with dynamic rotation across 10 presets:
    - **Grasslands 1–5** (`ds2_ExpLeagueGrasslands` / `ds1Duo_ExpLeagueGrasslands`, IDs `1200009`–`1200018`)
    - **Desert 1–5** (`ds2_ExpLeagueDesert` / `ds1Duo_ExpLeagueDesert`, IDs `1200022`–`1200031`)
  - Supports time-based rotation via `ROTATION_INTERVAL` or manual override via `FORCE_MAP_INDEX` (currently set to `6` — Desert 2).

### 4. Login, Home Screen & Shop
- **`Classes/Protocol/Messages/Client/LoginMessage.py`**
  - Uses `db.currentID` for new account ID allocation and loads persisted characters via `db.getPlayerCharacters()` on login.
- **`Classes/Protocol/Messages/Server/OwnHomeDataMessage.py`**
  - Reloads latest player state, characters, crystals, and coins from SQLite before encoding.
  - Uses `MapRotation.get_rotation_payload()` for active solo/duo map and modifier encoding.
  - Dynamically serializes `trophies`, `expTokens`, crystals, and commodity resources instead of static placeholders.
  - Encodes `eventManager.purchaseCounts` from `player.purchased_offers`.
  - Replaced the hardcoded 97-item `milestones` list with dynamic `player.claimed_rewards`, `player.premium_milestones`, and `player.trophy_milestones` arrays (also fixing the duplicate `trophy_milestones` reflection call).
  - Updated `gemT.t` to `99999999999`.
- **`Classes/Logic/Reflectable/LogicShopEntry.py`** & **`Classes/StaticData/offers.json`**
  - Filters out already-purchased one-time offers (`bLimit: true`, now the default) using `player.purchased_offers`.
  - Updated `LogicTimeObject` timer from `1000` to `-9`.
  - Updated `offers.json` with a free limited crystal offer (`index: 4`, `cost: 0`, `amount: 20`, `offerID: 2`, `itemID: 300000`, `resourceID: 1`, `bLimit: true`) under category `"i"`.
- **`Classes/Protocol/Messages/Server/LoginOkMessage.py`** & **`Classes/StaticData/configuration.json`**
  - `LoginOkMessage` now reads the server environment from `serverSession.environment` instead of hardcoding `"prod"`.
  - `configuration.json` sets `"environment": "dev"`.
- **`Classes/Protocol/Messages/Server/ShutdownStartedMessage.py`**
  - Changed default `time` from `0` to `5`.

### 5. Client Commands
- **`Classes/Protocol/LogicCommandManager.py`**
  - Registered `502` (`LogicClaimRewardCommand`), `515` (`LogicMineRushStartCommand`), and `519` (`LogicBuyOfferCommand`).
- **`Classes/Protocol/Commands/Client/LogicClaimRewardCommand.py`** *(new, ID `502`)*
  - Claims milestone / trophy road rewards, persists `claimed_rewards` and `trophy_milestones` in SQLite, and grants `+100` coins.
- **`Classes/Protocol/Commands/Client/LogicBuyOfferCommand.py`** *(new, ID `519`)*
  - Reads the active shop offer from `Classes/StaticData/offers.json`, awards crystals via `db.addCrystals()`, and records the purchased offer index in SQLite.
- **`Classes/Protocol/Commands/Client/LogicMineRushStartCommand.py`** *(new, ID `515`)*
  - Implements `LogicDebugCommand` (`515`), triggering `LoginFailedMessage` with error code `1` for testing.
- **`Classes/Protocol/Commands/Client/LogicUnlockCharacterCommand.py`** *(ID `531`)*
  - Persists unlocked characters in the `characters` SQLite table via `db.addCharacter()`.
- **`Classes/Protocol/Commands/Client/LogicUnlockEmoteCommand.py`** *(new, ID `536`)*
  - Implements emote unlocking with persistence via `db.addEmote()` *(not yet registered in `LogicCommandManager.CommandIDs`)*.

### 6. Cryptography, Networking & Tooling
- **`Classes/Networking/PepperEncrypter.py`**
  - Replaced the custom C extension `_tweetnaclSquad` with `pynacl` (`nacl.bindings`), removing the need to compile the C extension via `cryptoInstaller.py`.
- **`Main.py`**
  - Changed default bind address from `0.0.0.0:9339` to `192.168.1.120:9339` (adjust to `0.0.0.0` or your local IP as needed).
- **`test_client.py`** *(new)*
  - Added a standalone Python test client that performs a Pepper handshake (`10100` `ClientHelloMessage` -> `20100` `ServerHelloMessage`) and sends an encrypted `10101` `LoginMessage`.

---

## Setup Process
To use this server, you need a pre-patched client which you can get [here](https://mega.nz/file/vscRxA6R#b4-RQ90YB9SqjCDKr_JkgawVDZ8TF6E2F0DCp3aVaFo). The client is set to connect locally by default, and `libhaccycat.so` is not compiled so you can point it to your server host.

1. Install dependencies:
   ```bash
   pip install pynacl
   ```
   *(Legacy note: `cryptoInstaller.py` is kept from OpenSquad, though `PepperEncrypter.py` now uses `pynacl` directly.)*
2. Check the bind IP/port in `Main.py` (currently `("192.168.1.120", 9339)` — change to `"0.0.0.0"` if you want to listen on all interfaces).
3. Start the server:
   ```bash
   python Main.py
   ```
4. Optionally verify the handshake and login flow locally with:
   ```bash
   python test_client.py
   ```

## DISCLAIMER
This Content and any of its Sub-contents are not affiliated with, endorsed, approved or specifically sponsored by Supercell, and Supercell is not responsible for it. For more information, see Supercell's Fan-Content Policy. This is a private server running separately from the official game servers. It's just for learning and fun — not meant to mess with the original game or cause any issues for the developers.

## Contributions
Pull requests and improvements are welcome!

## Special Thanks ⭐
- [8-bitHacc](https://github.com/8-bitHacc/OpenSquad) - Original OpenSquad server base
- [S.B](https://www.github.com/PeterHackz) - Original Frida Script
- [Gabriel5](https://github.com/Gabriel55ita) - Reflection, some packet dumps and help with cryptography
# Revive-Squad
