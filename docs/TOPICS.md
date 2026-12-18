# Topics

`topics/` holds 31 ready scripts (about one month of daily videos). Files are numbered; the next unused one is picked each day.
Run `./run_local.sh --list-topics` to see which ones are already used.

| # | Slug | Topic |
| --- | --- | --- |
| 001 | `what-a-cpu-cache-does` | What Does a CPU Cache Actually Do? |
| 002 | `how-a-cpu-executes-instructions` | How Does a CPU Execute an Instruction? |
| 003 | `why-linux-uses-swap` | Why Does Linux Use Swap? |
| 004 | `linux-file-system-tour` | A Beginner Tour of the Linux File System |
| 005 | `how-a-psu-works` | How a PC Power Supply Works |
| 006 | `motherboard-chipset-explained` | What Does a Motherboard Chipset Do? |
| 007 | `how-ram-works` | How RAM Works: DRAM, Ranks and Latency |
| 008 | `how-ssds-store-data` | How Do SSDs Store Data Without Moving Parts? |
| 009 | `how-a-gpu-renders-a-frame` | How a GPU Renders a Frame |
| 010 | `cpu-pipeline-branch-prediction` | CPU Pipelines and Branch Prediction |
| 011 | `how-overclocking-works` | How Overclocking Works |
| 012 | `what-is-the-linux-kernel` | What Is the Linux Kernel? |
| 013 | `linux-permissions-explained` | Linux Permissions Explained |
| 014 | `what-is-a-linux-distribution` | What Is a Linux Distribution? |
| 015 | `systemd-explained` | systemd Explained |
| 016 | `how-uefi-boots-a-pc` | How UEFI Boots a PC |
| 017 | `file-systems-explained` | File Systems Explained: ext4, Btrfs and FAT |
| 018 | `nvme-pcie-explained` | NVMe and PCI Express Explained |
| 019 | `cpu-cooling-explained` | CPU Cooling Explained |
| 020 | `how-transistors-work` | How a Transistor Works |
| 021 | `from-sand-to-silicon` | From Sand to Silicon: How Chips Are Made |
| 022 | `cpu-cores-threads-smt` | CPU Cores, Threads and SMT |
| 023 | `how-usb-works` | How USB Works |
| 024 | `what-is-firmware` | What Is Firmware? |
| 025 | `how-a-hard-drive-works` | How a Hard Drive Works |
| 026 | `retro-sound-blaster-16` | Retro Hardware: Sound Blaster 16 |
| 027 | `retro-commodore-64` | Retro Hardware: Commodore 64 |
| 028 | `retro-intel-4004` | Retro Hardware: Intel 4004 |
| 029 | `retro-3dfx-voodoo` | Retro Hardware: 3dfx Voodoo |
| 030 | `linux-command-line-basics` | Linux Command Line Basics |
| 031 | `virtual-memory-and-paging` | Virtual Memory and Paging |

## Add more topics

Copy `topics/001-what-a-cpu-cache-does.json` to `topics/032-your-slug.json` and edit it:

- `slug`: lowercase letters, digits and hyphens (must be unique).
- `title`: up to 70 characters.
- `thumbnail_text`: 2 lines, each 14 characters or fewer, separated by `\n` (for example `"CPU CACHE\nEXPLAINED"`).
- `thumbnail_query`: one short Wikimedia Commons search phrase for the thumbnail photo.
- `summary`: 1 or 2 sentences for the top of the description.
- `sections`: 6 to 8 sections. Each has:
  - `heading`: 34 characters or fewer.
  - `caption`: 85 characters or fewer (shown at the bottom of the screen).
  - `narration`: 65 to 100 words, written the way you would say it out loud.
  - `image_queries`: 2 to 3 Wikimedia Commons search phrases, best first.
- Total narration: 540 to 640 words (the validator accepts 430 to 700; 590 words is about 4 minutes).
- `tags`: 8 to 12 tags. `hashtags`: 3 hashtags. `sources`: 2 to 4 real URLs.

Check a new file with:

```bash
./run_local.sh --topic 32 --skip-upload
```

The script validates the topic and builds it; the log shows which search query was used for each photo.
To test one photo query by itself:

```bash
python -c "from pipeline.images import pick_image; print(pick_image(['CPU die shot'], 'test.jpg'))"
```

Tips for photo queries (learned while testing the first 31 topics):

- Short, specific phrases work best: `Intel Core i7`, `DDR4 SDRAM module`, `ATX power supply`, `GNOME 40`, `M.2 SSD`.
- Very long queries often return nothing, because the pipeline requires at least half of the query words to appear in the photo title or description.
- Single words that are also common names or places can return unrelated photos: avoid `swap`, `power`, `Ubuntu`, `Fedora`, `Noctua`, `ASUS`, `Maxtor`, `ext4`, `map`.
- The pipeline rejects titles that look like diagrams, logos, icons, charts, maps or clip art. Ask for the physical object or the desktop screenshot.

Commit the new topic file. The daily workflow uses it automatically.
