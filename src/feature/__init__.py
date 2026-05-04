"""Feature extraction for sEMG signals.

Provides time-domain, frequency-domain, and time-frequency feature extractors
for windowed 8-channel sEMG data.
"""

from .time_domain import TimeDomainExtractor
from .freq_domain import FreqDomainExtractor
from .time_freq import TimeFreqExtractor

__all__ = ["TimeDomainExtractor", "FreqDomainExtractor", "TimeFreqExtractor"]
