# SimpCity Downloader

A Python-based tool that automatically downloads content from SimpCity threads. Simply provide a thread URL, and the downloader will visit every page, extracting and downloading supported content from each post.

> [!CAUTION]
> **Use at your own risk.**
>
> Using automated downloading tools may violate SimpCity's Terms of Service. Your account may be subject to rate limiting, suspension, or a permanent ban if such activity is detected.

## Requirements

Before getting started, make sure you have the following:

- **[uv](https://docs.astral.sh/uv/)** – A fast Python package and project manager.
- **[SimpCity account](https://simpcity.cr)** – An active account is required to access threads.
- **Cookie extraction tool** – A browser extension capable of exporting cookies in Netscape format:
  - [cookies.txt for Chrome / Chromium](https://chromewebstore.google.com/detail/cclelndahbckbenkjhflpdbgdldlbecc?utm_source=item-share-cb)
  - [cookies.txt for Firefox](https://addons.mozilla.org/en-GB/firefox/addon/cookies-txt/)

## Download

There are two ways to download the project.

### Option 1: Clone using Git

If you have [Git](https://git-scm.com/) installed, open a terminal and run:

```bash
git clone https://github.com/Mogrul/simpcity
```

### Option 2: Download from GitHub

1. Visit the [SimpCity Downloader GitHub repository](https://github.com/Mogrul/simpcity).
2. Click the green **Code** button.
3. Select **Download ZIP**.
4. Extract the downloaded archive to your preferred directory.

## Setup & Usage

Follow these steps to get started.

### 1. Sign in to SimpCity

Visit [simpcity.cr](https://simpcity.cr) and sign in to your account.

### 2. Export your cookies

Using your preferred browser extension:

1. Navigate to SimpCity.
2. Click the cookies.txt extension.
3. Select **Copy current site**.
4. Copy the exported cookie data.

### 3. Create your cookies file

Create a file named `cookies.txt` in the root directory of the downloaded project.

Paste your exported cookie data into this file and save it.

Your project directory should now look something like this:

```text
simpcity/
├── cookies.txt
├── pyproject.toml
└── ...
```

### 4. Install dependencies

Open a terminal in the project directory and run:

```bash
uv sync
```

This will install the required dependencies and create the project's virtual environment.

### 5. Run the downloader

Execute the following command, replacing the example URL with your desired thread URL:

```bash
uv run python -m simpcity https://example/thread
```

The downloader will then process the thread, visit its pages, and download supported content.

## Command-Line Arguments

The downloader supports several optional command-line arguments to customise its behaviour.

| Argument | Default | Description |
|---|---|---|
| `--debug` | `False` | Enables debug logging for troubleshooting. |
| `--creator-metadata` | `False` | Saves creator and download metadata, including information about files, posts, and authors, to a database in the creator's download directory. |
| `--download-dir` | `Downloads/simpcity` | Specifies the directory where downloaded content will be saved. |
| `--cookies-file` | `./cookies.txt` | Specifies the path to the Netscape-format cookies file. |

### Examples

**Enable debug logging:**

```bash
uv run python -m simpcity https://example/thread --debug
```

**Specify a custom download directory:**

```bash
uv run python -m simpcity https://example/thread --download-dir ./my-downloads
```

**Enable creator metadata:**

```bash
uv run python -m simpcity https://example/thread --creator-metadata
```

**Use a custom cookies file:**

```bash
uv run python -m simpcity https://example/thread --cookies-file ./session/cookies.txt
```

---

## Project Information

- **Repository:** [github.com/Mogrul/simpcity](https://github.com/Mogrul/simpcity)
- **Package manager:** [uv](https://docs.astral.sh/uv/)
- **Language:** Python

## License

This project is licensed under the
[PolyForm Noncommercial License 1.0.0](LICENSE).

You are free to use, modify, and redistribute this software
for non-commercial purposes.

Commercial use is strictly prohibited.

