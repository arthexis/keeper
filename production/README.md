# Keeper chronicle studio — prototype

Local-first tools for a global, asynchronous tabletop chronicle. The Storyteller speaks; Keeper turns narration into an editable episode. This standalone Python 3.11+ CLI deliberately does not import the legacy Django application or its dependencies.

## Workflow

1. Put original narration and all private files in `production/work/` (ignored). Never commit private recordings, transcripts, character secrets, model weights or generated media.
2. Set up local Whisper and FFmpeg per [issue #4](https://github.com/arthexis/keeper/issues/4). From the repository root, run in the dedicated virtual environment:

   ```powershell
   whisper production/work/AwakenedInvite.mp3 --model small.en --language en --output_format all --fp16 False --output_dir production/work
   ```

3. Review the timestamped JSON. Keep the raw transcript; save corrections in a separate JSON with the same segment structure. Create an optional reference manifest (see `example-references.json`). References are editorially approved text cards; automatic lore extraction and image overlays are future work.
4. Render locally (FFmpeg with libass and libx264 required):

   ```powershell
   python production/render.py production/work/AwakenedInvite.mp3 production/work/invitation.mp4 --title "Episode 000 - The Invitation" --transcript production/work/AwakenedInvite.json --references production/example-references.json
   ```

   Omit `--transcript` and/or `--references` for a waveform-only draft. Omit the example references for the real episode unless their timings are reviewed. Use `--voice clean` to disable the artistic echo. An existing output is never overwritten.
5. Review audio, timing and overlays before publication. This CLI never uploads anything.

## Scope

1280x720, 30 fps, H.264/AAC, dark archive background, waveform driven by the treated voice, optional timed captions and reference text. The example manifest uses invented demonstration timings, not the real recording. Input is never altered. No database migrations, cloud services, automatic publication or new game rules.

Later: editor-approved image/reference assets, scene previews, transcript revision provenance, episode records linked to existing character and content models, player declarations and Storyteller-only visibility. Do not duplicate existing domain models.

## Tests

```sh
python -m unittest discover -s production -p 'test_*.py'
```

The integration test needs FFmpeg and ffprobe with libass/libx264; it uses a generated tone and temporary output, never real narration.
