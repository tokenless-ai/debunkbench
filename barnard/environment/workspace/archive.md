# Barnard's star (GJ 699)

This retrospective replay opens with observations before BJD 2456658.5
(the start of 2014 to calendar-day precision). Later observations are
withheld for the review. The optical archive covers 1997–2017 (Ribas et al.
2018, VizieR J/other/Nat/563.365). HPF covers 2018–2020 and ESPRESSO covers
2019–2023.

- `optical_rv.csv`, `hpf_rv.csv` and `espresso_rv.csv` report relative radial
  velocities and their quoted one-sigma measurement errors, both in m/s.
  ESPRESSO velocities are relative to one reference observation.
- `halpha.csv` and `calcium_s.csv` report dimensionless optical
  chromospheric indices (H-alpha and Ca II H&K S) and their quoted
  one-sigma errors. `espresso_fwhm.csv` reports the relative width of the
  ESPRESSO cross-correlation function in m/s, a line-shape activity
  indicator, and its quoted error.
- `bjd` is barycentric Julian date in days. The `instrument` field identifies
  the spectrograph and, where supplied, its configuration.

The optical archive uses APF (Lick), CARMENES (Calar Alto), HARPSpre and
HARPSpost (ESO 3.6 m at La Silla, before and after the 2015 fibre upgrade),
HARPSN (Telescopio Nazionale Galileo), HIRES (Keck I), PFS (Magellan Clay),
and UVES (VLT). HPF is the near-infrared Habitable-zone Planet Finder on
the Hobby–Eberly Telescope. HPFpre and HPFpost denote configurations before
and after its August 2018 thermal cycle. An HPF row represents one telescope
track. ESPRESSO is the optical spectrograph on the VLT; ESPRESSO18 and
ESPRESSO19 denote its configurations before and after its mid-2019
intervention.
