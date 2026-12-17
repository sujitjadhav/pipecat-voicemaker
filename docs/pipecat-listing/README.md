# Listing on docs.pipecat.ai

Pipecat lists community integrations through a PR to https://github.com/pipecat-ai/docs:

1. `api-reference/server/services/tts/voicemaker.mdx`: copy `voicemaker.mdx` from this folder,
   with the demo video link in place of `DEMO-VIDEO-URL`.
2. `api-reference/server/services/supported-services.mdx`, in the Text-to-Speech table:

   ```
   | [Voicemaker](https://docs.pipecat.ai/api-reference/server/services/tts/voicemaker.md) | `uv add pipecat-voicemaker` | Community |
   ```

3. `docs.json`: add the page to the TTS navigation group, and a redirect entry like the other
   community TTS pages.
4. Put the demo video (30-60 s, showing an interruption) in the PR description, then post the PR in
   the #community-integrations channel on https://discord.gg/pipecat.

Pipecat does not review or maintain community packages; Voicemaker maintains this one and should
keep it working with new Pipecat releases.
