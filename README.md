# VoteMate

Hi! I built **VoteMate** to make school house elections easy, fair, and completely digital. No more counting hundreds of paper slips after school!

It has two apps:
- **Admin Portal (`program.py` / `VoteMateAdmin.exe`)** — for teachers and election coordinators to add candidates, create custom posts, generate one-time voting codes (OTVCs), manage voting booths, and check results.
- **Voting Kiosk (`voting.py` / `VoteMateKiosk.exe`)** — for students to pick their house, enter their secret OTVC, cast their vote, and confirm it.

---

## How to Use VoteMate

### Running from Python
Make sure you have Python 3 installed (it already comes with `tkinter` and `sqlite3`, so you don't need to install any extra packages!).

1. Start the Admin Portal:
   ```powershell

   python program.py
   ```
2. On your very first launch, VoteMate opens the **First-Time Admin Setup** screen—just type your Super Admin username and password to create your account and sign straight in!
3. Add candidates for **Yellow, Red, Blue, and Green** houses (and any custom school-wide posts like *Sports Secretary*).
4. Go to **OTVC Codes**, choose a house, generate codes, and save them as a printable 4-column `.txt` file.
5. Go to **Kiosks & Server**, register a booth (for example `booth-1` with a password).
6. Click **Launch Kiosk** (or run `python voting.py`).

### Using Multiple Laptops on School Wi-Fi / LAN
Only the **Admin PC** keeps the database (`voting.db`). Extra booth laptops never touch it!

1. On the **Admin PC**, open **Kiosks & Server** and click **Start Server**.
   - VoteMate automatically shows your LAN URL (like `http://192.168.1.50:8080`) with a **Copy URL** button—no need to search for IP addresses.
   - If Windows Firewall blocks connections, allow TCP port `8080`:
     ```powershell
     netsh advfirewall firewall add rule name="VoteMate LAN Server" dir=in action=allow protocol=TCP localport=8080
     ```
2. On each **Booth Laptop**, run `VoteMateKiosk.exe` (or `python voting.py`).
3. Choose **LAN Server**, paste the URL, and click **Test** to check the connection.
4. Sign in with that booth's ID and password, then set a **session Exit Password** for that voting session.
5. Students can now vote from multiple laptops at the exact same time!

*(VoteMate remembers your mode, server URL, and booth ID in `kiosk_config.json`, so you don't have to type them again next time.)*

---

## How I Built This — My "What If?" Questions

While building and improving VoteMate, I kept thinking of tricky things that could actually happen on election day in school:

**1. What if a student tries to close the voting kiosk using Esc, Alt+F4, or the X button?**
When a teacher starts a voting session, they set a **session Exit Password**. Nobody can close the kiosk without typing that exact Exit Password (or the Super Admin password).

**2. What if someone kills the kiosk using Task Manager and starts it again?**
All votes already cast are saved safely inside SQLite (`WAL` mode). Because the kiosk didn't close cleanly, the server keeps that booth marked as **`active`**. The moment someone reopens it, voting is blocked until a teacher enters the Exit Password or Super Admin password to unlock it.

**3. What if two or three laptops are used for voting at the same time?**
Putting one `.db` file on a shared folder can break SQLite and let anyone mess with the file. So I built a small central LAN server (`server.py`) that runs **only** on the Admin PC. Booth laptops talk to it over HTTP and never see `voting.db`.

**4. What if someone on the school Wi-Fi tries to send fake requests to the server?**
Every booth has its own **Booth ID and password**, and gets a secret Bearer token after login. Requests without a valid, enabled booth token are rejected (`401`). Booth tokens can *only* verify codes and cast votes—they can never see results, edit candidates, or reset the election. Admins can also **Revoke** any booth with one click, and repeated wrong guesses get rate-limited.

**5. What if a student tries to vote twice with the same code?**
Each OTVC is stored as a SHA-256 hash. Inside a single `BEGIN IMMEDIATE` database transaction, VoteMate marks the code as used **and** records the vote together—only at the final **Submit Vote** click. So canceling halfway doesn't waste a student's code, and reusing a code is impossible even across multiple laptops.

**6. Can anyone figure out who voted for whom?**
No! The `ballots` table has zero link to `otvc_codes` or `kiosk_id`. Once a vote is cast, nobody can trace it back to a student or a code.

**7. What if someone secretly opens `voting.db` and changes a vote count?**
Every ballot is chained together with a SHA-256 hash (`prev_hash` + `record_hash`). In the Admin Portal, clicking **Verify Ballot Integrity** checks the entire chain and immediately alerts if even one row was edited or deleted.

**8. What if a student's name has spaces or apostrophes (like `O'Brien`)?**
Older code built SQL strings directly, which could crash or allow SQL injection. VoteMate now uses parameterized queries everywhere, so names with spaces or apostrophes work safely.

**9. What if the Admin wants to stop voting at the end of the day?**
Just click **Election: OPEN (Click to Close)** in the Admin Portal header. Every kiosk immediately shows a red banner and refuses any more votes.

---

## How It Works (Architecture)

Here is how all the pieces of VoteMate talk to each other (also available as an editable draw.io UML diagram in [`docs/architecture.drawio`](docs/architecture.drawio)):

![VoteMate Architecture](docs/arch/architecture.jpg)


- **Admin PC only:** Holds `voting.db` and runs `admin.py` (plus `server.py` when using multiple laptops).
- **Booth laptops:** Only run `voting.py`. They never get `voting.db` or election results—they only send vote checks and ballots using their booth token.
- **Database (`database.py`):** One clean SQLite file in `WAL` mode with separate `otvc_codes` and `ballots` tables so nobody can link a student's code to their vote.
- **Security (`auth.py` & `services.py`):** Hashed passwords (`PBKDF2`), hashed OTVC codes (`SHA-256`), atomic `BEGIN IMMEDIATE` voting transactions, and a SHA-256 hash chain on every ballot to catch tampering.

---

## Screenshots

| Screen | Preview |
|---|---|
| First-Time Admin Setup | ![First-Time Admin Setup](docs/screenshot/first-time-admin.png) |
| OTVC Code Entering | ![OTVC Code Entering](docs/screenshot/otvc-code.png) |
| Kiosks & LAN Server Control | ![Kiosks and Server](docs/screenshot/kiosk-server.png) |
| Voting Kiosk Sign-In | ![Kiosk Login](docs/screenshot/kiosk-login.png) |
| Choosing a Vote (Ballot) | ![Choosing Vote](docs/screenshot/choosing-vote.png) |
| Password-Protected Booth Exit | ![Exit Booth](docs/screenshot/exit-booth.png) |
| Election Results | ![Election Results](docs/screenshot/result.png) |

---

## Building Portable Windows `.exe` Files

> **Platform note:** The pre-built `.exe` binaries are for **Windows**. The Python source code itself also runs on **Linux** and **macOS** (using Python 3 with `tkinter`), though build instructions for those platforms are not included here.

If you want to run VoteMate on school PCs without installing Python:

```powershell
pip install pyinstaller

pyinstaller --noconsole --onefile --icon=icon2.ico --name VoteMateAdmin `
  --add-data "icon2.ico;." --add-data "image2.png;." --add-data "f.png;." --add-data "f2.png;." `
  program.py

pyinstaller --noconsole --onefile --icon=icon2.ico --name VoteMateKiosk `
  --add-data "icon2.ico;." --add-data "image2.png;." --add-data "f.png;." --add-data "f2.png;." `
  voting.py
```

Copy `VoteMateAdmin.exe` and `VoteMateKiosk.exe` from `dist\` to the Admin PC, and only `VoteMateKiosk.exe` to any extra booth laptops.

---


## How I Used AI

I wanted to be honest about where AI helped me while building **VoteMate**:

- **Tech stack & library research:** Asking which Python libraries would work best for a desktop app, local database, and image handling (like `tkinter`, `sqlite3`, and `Pillow`).
- **Packaging as `.exe`:** Learning how to use **PyInstaller** commands to bundle the app and its images into portable Windows `.exe` files.
- **Understanding syntax & how things work:** Getting simple explanations for tricky syntax or error messages while reading the **official documentation** for Python, Tkinter, SQLite, and PyInstaller.
