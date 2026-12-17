#
# Copyright (c) 2026, Voicemaker
#
# SPDX-License-Identifier: BSD 2-Clause License
#

"""Voicemaker text-to-speech for Pipecat."""

from .tts import VoicemakerHttpTTSService, VoicemakerTTSSettings
from .version import __version__

__all__ = ["VoicemakerHttpTTSService", "VoicemakerTTSSettings", "__version__"]
