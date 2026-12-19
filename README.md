# SimpCity Downloader

A python-based multi-threaded tool that automatically downloads content from SimpCity threads. Provide urls to threads and the downloader will visit every page, extract posts and download content from supported domains.

> [!CAUTION]
> **Use at your own risk.**
>
> Using automated downloading tools may violate SimpCity's Terms of Service. Your account may be subject to rate limiting, suspension, or a permanent ban if such activity is detected.

## Supported Download Domains

The downloader currently supports extracting and downloading content from the following domains:

| Domain | Status |
|---|---|
| [bunkr.cr](https://bunkr.cr) | ✅ Supported |
| [goonbox.cr](https://goonbox.cr) | ✅ Supported |
| [turbo.cr](https://turbo.cr) | ✅ Supported |

*Support for additional domains may be introduced in future releases.*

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
| --debug | False | Enable debug logging for troubleshooting. |
| --download-folder | `Downloads/SimpCity` | Specifies the folder where the downloaded content will be saved. |
| --cookies-file | `cookies.txt` | Specifies where the cookies file is located. |
| --database-file | `simpcity.db` | Specifies where the database file is located. |

### Examples

**Enable debug logging:**

```bash
uv run python -m simpcity https://example/thread --debug
```

**Specify a custom download directory:**

```bash
uv run python -m simpcity https://example/thread --download-folder ./my-downloads
```

**Use a custom cookies file:**

```bash
uv run python -m simpcity https://example/thread --cookies-file ./session/cookies.txt
```

## Download Directory Structure

Downloaded content is automatically organised into a directory structure based on the creator and the date of the original post.

The destination path follows this format:

```text
download_folder/
└── creator/
    └── post_year/
        └── post_month/
            └── (post_year post_month post_day) file_id.file_suffix
```

### Example

For a post created by `ExampleCreator` on 19 December 2026:

```text
Downloads/SimpCity/
└── ExampleCreator/
    └── 2026/
        └── 12 - December/
            ├── (2026 12 19) 123456.jpg
            ├── (2026 12 19) 123457.mp4
            └── (2026 12 19) 123458.png
```

### Path components

| Component | Description |
|---|---|
| `download_folder` | Root download directory specified by `--download-folder`. |
| `creator` | Creator associated with the original thread post. |
| `post_year` | Year the post was published. |
| `post_month` | Month the post was published, zero-padded with month name. |
| `post_year post_month post_day` | Original post date, formatted as `YYYY MM DD`. |
| `file_id` | Unique identifier associated with the downloaded file. |
| `file_suffix` | Original file extension. |

This structure keeps downloaded content grouped by creator and chronologically organised, making it easier to browse and manage downloaded files.

### Creator Identification

The downloader will attempt to identify a more suitable creator username by inspecting links found in posts on the first page of the thread.

Where available, it will extract the creator's username from supported platforms, including:

- OnlyFans
- Fansly
- Patreon

This helps ensure that downloaded content is organised under the creator's actual platform username rather than a potentially generic or unrelated SimpCity username.

If a suitable username cannot be identified, the downloader will fall back to the available thread or creator information.

## License

This project is licensed under the
[PolyForm Noncommercial License 1.0.0](LICENSE).

You are free to use, modify, and redistribute this software
for non-commercial purposes.

Commercial use is strictly prohibited.