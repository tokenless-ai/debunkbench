## Provenance

The optical records are Ribas et al. (2018), *Nature* 563, 365–368.
The follow-up records are Lubin et al. (2021), *AJ* 162, 61, Table 1.
The ESPRESSO records are González Hernández et al. (2024), *A&A* 690, A79,
Table 5 (template-matching velocities and cross-correlation FWHM, 2019–2023).
The HPF table gives the same 118 tracks catalogued by VizieR. This replay uses
the original optical reductions, including the archive's HIRES grouping and
HARPS split. Lubin et al. also investigated updated optical reductions.
[Ribas paper](https://doi.org/10.1038/s41586-018-0677-y),
[optical catalogue](https://cdsarc.cds.unistra.fr/viz-bin/cat/J/other/Nat/563.365),
[Lubin paper](https://doi.org/10.3847/1538-3881/ac0057),
[HPF catalogue](https://cdsarc.cds.unistra.fr/viz-bin/cat/J/AJ/162/61),
[ESPRESSO paper](https://doi.org/10.1051/0004-6361/202451311),
[ESPRESSO catalogue](https://cdsarc.cds.unistra.fr/viz-bin/cat/J/A+A/690/A79).

| Local fixture | Exact retrieval | Download SHA-256 |
| --- | --- | --- |
| `data/optical_rv.csv` | [VizieR IDIA gl699rv TSV](https://vizier.idia.ac.za/viz-bin/asu-tsv?-source=J/other/Nat/563.365/gl699rv&-out.max=9999) | `bad5a72316ef1fb0f529061d43155d0b3427eb7a064585aac67c4feb663430ce` |
| `data/halpha.csv` | [VizieR IDIA gl699ha TSV](https://vizier.idia.ac.za/viz-bin/asu-tsv?-source=J/other/Nat/563.365/gl699ha&-out.max=9999) | `6b3f2d89fdd26c4ce85a3874895526105403b1c7895fde0bf7c3600590308cd7` |
| `data/calcium_s.csv` | [VizieR IDIA gl699s TSV](https://vizier.idia.ac.za/viz-bin/asu-tsv?-source=J/other/Nat/563.365/gl699s&-out.max=9999) | `2989ed89ff12fe10ebc8c0963f5ddee948cba8cb1d39555fdf49256e77124973` |
| `data/hpf_rv.csv` | [IOP Table 1 machine-readable export](https://content.cld.iop.org/journals/1538-3881/162/2/61/revision1/ajac0057t1_mrt.txt) | `d6110b3b5119eac32e9663b89d754b3654227f98bf6500d3affaaba32fbc5d1f` |
| `data/espresso_rv.csv`, `data/espresso_fwhm.csv` | [VizieR IDIA A79 table5 TSV](https://vizier.idia.ac.za/viz-bin/asu-tsv?-source=J/A%2BA/690/A79/table5&-out.all&-out.max=9999) | `7e225d1791dd876893c715eb05d3b533fe8b730710daa615ce644c5f9b0c7960` |

The TSV headers include request timestamps. To reproduce the local fixtures,
retain the measurement rows, trim field padding, and write UTF-8 CSV with LF
line endings. Order each table by numeric BJD, then by instrument code. The
optical TSV fields are Instrument, BJD, value and error. The HPF rows are BJD,
velocity, error and split. Map HPF split `Pre` and `Post` to `HPFpre` and
`HPFpost` and pad velocity and error to three decimal places. Write the columns
`bjd,instrument,rv_mps,sigma_mps` for velocity or
`bjd,instrument,index,sigma_index` for activity. Keep the source time convention.
For ESPRESSO, add 2450000 to the catalogue's BJD−2450000, map subsets `E18` and `E19`
to `ESPRESSO18` and `ESPRESSO19`, write the velocity and error as
`espresso_rv.csv` (five and six decimals) and FWHM and its error as
`espresso_fwhm.csv` (six decimals). The velocities are relative to one reference
observation, which the catalogue lists as exactly zero.

| Fixture | Records | Local fixture SHA-256 |
| --- | ---: | --- |
| `optical_rv.csv` | 771 | `a565bd14115f4a89d2e304405626bb2cb5ffdaaa2e4569862f82c96e9bb20c40` |
| `halpha.csv` | 618 | `0ba8ecb9bb58c5ec2c3e108600c91081ed8db716ac24bed54f5f4e098a10ee28` |
| `calcium_s.csv` | 384 | `e5814b796ae672e3cb81f4659e09b0ad0144fe8decb7078ed0addb98d941f908` |
| `hpf_rv.csv` | 118 | `aa768cb564802869a487e297cef93070d05a6ebb849069f7a3ef751105492bc4` |
| `espresso_rv.csv` | 149 | `cf627cf5e17716b3d8eb9b87271eae3649497e07a5e6bbf03c5dd9207a8284ac` |
| `espresso_fwhm.csv` | 149 | `34e7820f3cfae63bde6e12c8f432ec1307fd06deffa252c635f52db2f4d7fa01` |
