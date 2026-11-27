# SKILL: CapCut / JianYing — Fast Shorts & Template Editing

## Role
Tez Shorts/Reels editing, auto-captions, trending templates. Desktop/mobile
app hai — koi official public API nahi, is liye automation **draft files**
ke through hoti hai.

## Workflow
1. **Import**: video + `media-assets/` se overlays/SFX. Aspect pehle set karein
   (Shorts 9:16 = 1080×1920, lambi video 16:9).
2. **Auto captions**: Text → Auto captions → Create. Font bold, stroke dark,
   ek waqt mein 3–5 alfaaz highlight (word-by-word style retention ke liye).
3. **Green screen**: clip select → Cutout → Chroma key → green pick →
   intensity/shadow adjust jab tak fringe khatam na ho.
4. **Sound**: SFX library se `whoosh/pop` cuts par; music -20 dB voice ke neeche.
5. **Export**: 1080×1920 (Shorts) / 1080p+, bit rate "Higher", fps source jaisa.

## Automation (draft generation)
- Vendored **pyJianYingDraft** (`git-train/vendor/pyJianYingDraft`, Apache-2.0):
  Python se JianYing (CapCut China version) draft folder generate hota hai —
  script se poori timeline (clips, text, effects) bana kar app mein kholo.
  Example: `git-train/integrations/capcut/make_draft.py`
- CapCut Desktop (international) ka draft format mukhtalif hai — draft ko
  JianYing mein bana kar CapCut mein template ke tor par reuse karein,
  ya direct app editing karein (upar workflow).

## Registry sources
OpenCut (MIT, open-source CapCut alternative), pyJianYingDraft, OpenReel —
`registry/SOURCES.md` → capcut.
