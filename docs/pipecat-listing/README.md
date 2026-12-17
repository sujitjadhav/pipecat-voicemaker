# Listing on docs.pipecat.ai

Pipecat lists community integrations through a PR to https://github.com/pipecat-ai/docs:

1. `api-reference/server/services/tts/voicemaker.mdx`: copy `voicemaker.mdx` from this folder.
2. `api-reference/server/services/supported-services.mdx`, in the Text-to-Speech table:

   ```
   | [Voicemaker](/api-reference/server/services/tts/voicemaker) | `uv add pipecat-voicemaker` | Community |
   ```

3. `docs.json`: add `api-reference/server/services/tts/voicemaker` to the TTS navigation group
   (alphabetical, after `voiceai`), and a redirect from `/server/services/tts/voicemaker`.
4. Put the demo video (30-60 s, showing an interruption) in the PR description, then post the PR in
   the #community-integrations channel on https://discord.gg/pipecat.

Pipecat does not review or maintain community packages; Voicemaker maintains this one and should
keep it working with new Pipecat releases.
