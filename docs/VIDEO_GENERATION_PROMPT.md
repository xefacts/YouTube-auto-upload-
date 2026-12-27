# Video Generation Agent — File Format Spec (YouTube Auto-Upload)

Give this prompt to the video generation agent. Each channel has **four Drive
folders**: Long, Shorts, Thumbnails, SEO packs.

```text
================================================================
VIDEO GENERATION AGENT — FILE FORMAT SPEC
================================================================

Each channel has 4 Google Drive folders. Put every file in the right one:

  1. LONG folder       -> long videos, delivered as PARTS
  2. SHORTS folder     -> short videos, plus each short's SEO pack
  3. THUMBNAILS folder -> one thumbnail image per long video
  4. SEO folder        -> one SEO pack per long video

Every video, its thumbnail and its SEO pack share ONE base name (the title).

----------------------------------------------------------------
1) LONG VIDEOS — delivered as numbered PARTS (LONG folder)
----------------------------------------------------------------
Name each part EXACTLY as:

    <BaseName> part One.mp4
    <BaseName> part Two.mp4
    <BaseName> part Three.mp4
    ...

Rules:
- Part numbers start at 1 (One) and are consecutive. Use either words
  (One..Twenty) or digits ("part 1", "part 2") — both work. The word
  "chapter" works the same way ("chapter One"). Keep ONE style per video.
- BaseName = the video title (spaces OK). Never put the word "part" or
  "chapter" inside BaseName.
- All parts must have the same content format. The system exports the
  stitched video at 1920x1080 HD, so 16:9 source parts are ideal.
- The system stitches all parts in order into ONE 1080p video and uploads it
  as a single YouTube video.

----------------------------------------------------------------
2) SHORT VIDEOS — SHORTS folder
----------------------------------------------------------------
- Each short is ONE file: <BaseName>.mp4 (vertical 9:16, under 60 seconds).
- Its SEO pack goes INSIDE THE SAME SHORTS FOLDER: <BaseName>.txt
- Shorts are uploaded as they are. No stitching, and YouTube picks the
  thumbnail automatically.

----------------------------------------------------------------
3) SEO PACK — long videos go in the SEO folder
----------------------------------------------------------------
File: <BaseName>.txt (plain text, same base name as the video)

    Title: <the YouTube title>
    Tags: <tag1>, <tag2>, <tag3>

    <the full YouTube description: hook, key points, chapters such as
     "00:00 Intro", hashtags, links, channel line>

- The first line starts with "Title:". The "Tags:" line is comma-separated.
- Everything after is the description, copied to YouTube as-is.

----------------------------------------------------------------
4) THUMBNAIL — long videos, THUMBNAILS folder
----------------------------------------------------------------
File: <BaseName>.jpg (or .png) — same base name as the video.
- 1280x720 (16:9), at least 640px wide, under 2 MB.
- Set as the YouTube thumbnail. Without it, the system uses the video's
  first frame.
- Shorts do not need a thumbnail file.

----------------------------------------------------------------
5) UPLOAD ORDER (long videos — the delivery signal)
----------------------------------------------------------------
  1. ALL part videos first  (part One, part Two, ...)
  2. The thumbnail image    (THUMBNAILS folder)
  3. The SEO .txt LAST      (SEO folder)

The system treats the appearance of <BaseName>.txt as "video COMPLETE". It
waits until all parts and the thumbnail are present, then stitches and
uploads. For shorts, upload the .mp4 first and the .txt last, in the SHORTS
folder.

----------------------------------------------------------------
6) DAILY CLEANUP
----------------------------------------------------------------
When you create a NEW video for today, DELETE all files of the PREVIOUS
video from its folders (its parts, its thumbnail, its SEO pack and, for a
short, its .mp4 and .txt). Every folder must contain only the current
video's files.

----------------------------------------------------------------
EXAMPLE
----------------------------------------------------------------
LONG folder:       Famous Brands by Country part One.mp4
                   Famous Brands by Country part Two.mp4
                   Famous Brands by Country part Three.mp4
THUMBNAILS folder: Famous Brands by Country.jpg
SEO folder:        Famous Brands by Country.txt
SHORTS folder:     Brand Fact of the Day.mp4
                   Brand Fact of the Day.txt
================================================================
```

## How the pipeline consumes this (operator reference)

- **Four folders per channel**: `long_folder_id`, `shorts_folder_id`,
  `thumbnails_folder_id`, `seo_folder_id` in `CHANNELS_JSON`.
- **Parts**: grouped by base name, ordered by number, stitched with ffmpeg
  into one 1920x1080 H.264/AAC MP4 (CRF 18, high quality), uploaded once.
- **Completeness**: parts numbered `1..N` with no gaps AND the `<BaseName>.txt`
  pack present. Until then the run logs `waiting for ...` and nothing uploads.
- **Quality gate is OFF** (`QUALITY_GATE_ENABLED=false`): nothing is rejected
  for quality.
- **Thumbnail**: `<BaseName>.jpg` from the thumbnails folder. Without it,
  long videos (>60s) get their first frame. Shorts never get a first frame.
  Custom thumbnails need a phone-verified channel; otherwise a warning is
  logged and the upload still succeeds.
- **Pacing**: one stitched long video counts as ONE upload toward the daily cap.
- **Ledger**: every part is recorded, so a part set is never uploaded twice.
- **After upload**: parts, pack and thumbnail move to the processed folder
  (when `GOOGLE_DRIVE_PROCESSED_FOLDER_ID` is set).
