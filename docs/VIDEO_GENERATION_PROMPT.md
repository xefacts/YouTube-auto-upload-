# Video Generation Agent — File Format Spec (YouTube Auto-Upload)

Give this prompt to the video generation agent that produces the videos. It
describes exactly what files to drop into the Google Drive folder so the
auto-upload pipeline can stitch, describe, thumbnail and publish them.

```text
================================================================
VIDEO GENERATION AGENT — FILE FORMAT SPEC (YouTube Auto-Upload)
================================================================

Every video is delivered to the Google Drive folder as a "pack" of
files that ALL share ONE base name (the video's title).

----------------------------------------------------------------
1) VIDEO PARTS — required, in order
----------------------------------------------------------------
Deliver the video split into parts, each file named EXACTLY:

    <BaseName> part 1.mp4
    <BaseName> part 2.mp4
    <BaseName> part 3.mp4        (as many parts as needed)

Rules:
- BaseName = the video title. Spaces are allowed
  (example: "Famous Brands by Country").
- NEVER use the word "part" inside BaseName itself.
- Part numbers must start at 1 and be consecutive: 1, 2, 3 ...
- All parts must use the SAME resolution, fps and codec
  (MP4, H.264 video + AAC audio recommended) so they stitch cleanly.
- The system stitches the parts IN ORDER into ONE long video and
  uploads it as a single YouTube video.

----------------------------------------------------------------
2) SEO PACK — required, exactly one file, SAME base name
----------------------------------------------------------------
File name:

    <BaseName>.txt

Content format (plain text):

    Title: <the YouTube title for this video>
    Tags: <tag1>, <tag2>, <tag3>

    <the full YouTube description: hook line, key points,
     chapters like "00:00 Intro", hashtags, links, channel line>

Rules:
- First line must start with "Title:".
- A "Tags:" line with comma-separated tags.
- Everything after that is the description, copied to YouTube as-is.

----------------------------------------------------------------
3) THUMBNAIL — strongly recommended, SAME base name
----------------------------------------------------------------
File name (image file):

    <BaseName>.jpg        (or .png)

Rules:
- 1280x720 pixels (16:9), minimum 640px wide, under 2 MB.
- This image is set as the video's YouTube thumbnail.
- If the thumbnail file is missing, the system falls back to the
  video's first frame automatically.

----------------------------------------------------------------
4) UPLOAD ORDER — IMPORTANT (delivery signal)
----------------------------------------------------------------
Upload in this exact order:
  1. ALL part videos first  ("... part 1", "... part 2", ...)
  2. The thumbnail image    ("<BaseName>.jpg")
  3. The SEO .txt file LAST ("<BaseName>.txt")

The system treats the appearance of <BaseName>.txt as the signal
that the video is COMPLETE — it waits until every part and the
thumbnail are present, then stitches and uploads.

----------------------------------------------------------------
5) CLEANUP — daily, old parts must be deleted
----------------------------------------------------------------
When you create a NEW video for today:
- DELETE all files of the PREVIOUS video from the Drive folder
  (all its "part N" files, its .txt and its thumbnail image).
- The folder must only contain the CURRENT video's files.

----------------------------------------------------------------
COMPLETE EXAMPLE — what the folder should look like
----------------------------------------------------------------
    Famous Brands by Country part 1.mp4
    Famous Brands by Country part 2.mp4
    Famous Brands by Country part 3.mp4
    Famous Brands by Country.jpg
    Famous Brands by Country.txt

    Famous Brands by Country.txt content:
    Title: Where These 15 Famous Brands Actually Come From
    Tags: brands, geography, map, business history

    Ever wondered where the world's most famous brands were born? ...
    00:00 Intro
    00:12 Germany ...
    #Brands #Geography #MapChorus
================================================================
```

## How the pipeline consumes this (operator reference)

- **Parts** are grouped by base name and stitched with ffmpeg (lossless
  stream copy; re-encode fallback) into one video, then uploaded once.
- **Completeness rule**: parts numbered `1..N` with no gaps **and** the
  `<BaseName>.txt` pack present. Until then the run page shows
  `[parts] waiting for ...` and nothing is uploaded.
- **Quality gate is OFF** (`QUALITY_GATE_ENABLED=false` in the workflow):
  no technical or AI-quality rejections — whatever arrives is analysed
  for SEO and uploaded.
- **Thumbnail**: `<BaseName>.jpg` is set as the custom thumbnail; without
  one, long videos (>60s) get their first frame. (Custom thumbnails need
  the channel to be phone-verified — otherwise a warning is emitted and
  the upload still succeeds.)
- **Ledger**: every part file is recorded as published, so the same part
  set is never stitched or uploaded twice.
- **Cleanup after upload**: parts, pack and thumbnail are moved to the
  processed folder (when `GOOGLE_DRIVE_PROCESSED_FOLDER_ID` is set).
