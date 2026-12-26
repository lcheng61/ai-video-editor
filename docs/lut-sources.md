# LUT source inventory

Local audit, 2026-12-13. The primary ~/LUTs scan found 62 files with 61 hashes and 46 distinct eligible looks. The wider audit of ~/LUTs, ~/Downloads and the project included local reports and duplicate assets. It found 119 files with 72 hashes and the same 46 looks. Run lut-library to regenerate manifest.json with exact local paths, versions, SHA-256, domains, validation and equivalence groups. No third-party cubes are distributed with this project.

| Source and access | Observed inventory | Local action and compatibility |
|---|---|---|
| [DJI downloads](https://www.dji.com/sg/downloads/products/osmo-pocket-4p?set_region=SG) | 4 local files, 3 unique | Existing D-Log and D-Log 2 standard conversions and D-Log 2 Vivid. Terms for derivative distribution unverified. Keep camera grades private. Vivid excluded from adaptation. |
| [Pocket 4 math](https://github.com/uberadamfor4-ui/dji-pocket4-lut-math-materials) and [pocket-rec709](https://github.com/taliove/pocket-rec709) | 2 reference cubes and a shared DJI resource respectively | Existing shared D-Log digest checked. Application licensing does not establish DJI reuse rights. No additional imports. |
| [Codebater](https://github.com/Codebater/pocket4-luts#license) | 24 files, 12 distinct | Existing combined full-range D-Log 2 looks. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Codebater, retain source and license links and state changes. |
| [LUT Archive](https://lut.openanthropic.com/en/download) and [author repository](https://github.com/shisongsong/lut-studio/tree/cd8bcc9e5569ad8368ad624a4ad36f896d71679f/luts-src) | Site listed 64, 18 selected and verified | Direct archive unavailable. Imported 18 author originals from the repository using file hashes. [MIT notice](https://github.com/shisongsong/lut-studio/blob/main/LICENSE) retained locally. Interpret display looks as Rec.709 gamma 2.4. sRGB display response may differ. |
| [Local designer](../color_engine/designer.py) | 16 generated, 16 distinct | Local originals, Rec.709 creative. All 16 requested style families. |
| [Slaycamera](https://github.com/slaycamera/luts) | 5 observed | CC BY 4.0. Transfer unconfirmed, skipped. |
| [Joseph Carey](https://josephcarey.com/luts/) | Unverified | Apple Log material. Skipped for DJI. |
| [Juan Melara print emulation](https://juanmelara.com.au/blog/print-film-emulation-luts-for-download) | Unverified | Print workflow and commercial references only. Adaptation rights unverified. |
| [IWLTBAP](https://luts.iwltbap.com/) and [free utility](https://www.iwltbap.info/free-lut-log-to-rec709-and-rec709-to-log-conversion/) | Advertised 99+, distinct count unverified | Commercial collection and generic Log utility skipped. No verified DJI pairing or derivation terms. |
| [Luttie](https://luttie.app/luts) | Unverified | Conversion references only. Permissions and profile unconfirmed. |
| [FilmConvert](https://www.filmconvert.com/), [Dehancer](https://www.dehancer.com/), [Phantom via creator](https://www.joelfamularo.com/), [Leeming](https://www.leeminglutpro.com/), [Tropic Colour](https://tropiccolour.com/) | Unverified | Commercial research only. Phantom standalone domain unavailable. No purchase, download or reuse assumed. |

The 46 looks span different input contracts. Standard D-Log clips can use the 34 display looks after conversion. The additional 12 require verified D-Log 2. Counts measure mathematical distinctions within compatible domains. Quality and suitability require review on the intended footage.

For an optional offline MIT import, place the selected cubes and original LICENSE in a flat local directory and run `.venv/bin/python3 -m color_engine.cli lut-library --archive /path/to/directory`. Only [pinned hashes](../color_engine/verified.json) are copied. Preserve the applicable notices with any permitted copy. Permissions for a look do not extend to a camera conversion baked into a grade.

## Additional sources found by web search, 2026-12-25

Not hash-verified against a local copy like the table above — these are candidates to review and import yourself, not confirmed local inventory. Check each license before use, and note that some third-party licenses (like the MITNC-1.0 notice on the archive above) explicitly exclude AI coding agents from reading or processing the files — that check is on you, not something this table establishes.

| Source and access | License (as stated by the source) | Notes |
|---|---|---|
| [Juan Melara print emulation](https://juanmelara.com.au/blog/print-film-emulation-luts-for-download-old) | Unverified for adaptation/redistribution | Working professional colorist, blog-hosted, no account wall. Free Kodak 2383, Kodak 2393 and Fuji 3510 print-film emulations, each in `.cube` and `.xmp`. |
| [slaycamera/luts](https://github.com/slaycamera/luts) | CC BY 4.0 | Five original cinematic looks. Free for personal and commercial use including client work; attribution to "slay" required. |
| [sjclijie/grmod-origin-luts](https://github.com/sjclijie/grmod-origin-luts) | Mixed CC BY-SA 4.0 / MIT | 13 film-emulation LUTs rebuilt from GRKit recipes. Named contributors: Andrea Volpato (spektrafilm, CC BY-SA 4.0), Jan Lohse (spectral_film_lut, MIT). |
| [cybars69/lut-s](https://github.com/cybars69/lut-s) | CC0 | Public-domain-equivalent dedication. |
| [imnz730/LUTs — Kodak 2383 D55.cube](https://github.com/imnz730/LUTs/blob/master/Film%20Looks/Rec709%20Kodak%202383%20D55.cube) | No license file observed | Direct raw `.cube` path, Rec.709-targeted Kodak 2383 print emulation. Unverified reuse terms — no LICENSE found in the repo. |
| [Editor Hub](https://editor-hub.com/assets/luts) | MIT (per site, G'MIC Film-Luts collection) | 70 free `.cube`s including named film stocks and movie-inspired looks. |
| [Luttie](https://luttie.app/luts) | Unverified | Free Kodak 2383 `.cube` built for Rec.709 input specifically (not Cineon log like Resolve's stock LUT). No license terms found on site. |
| [Ravengrade Kharma LUTs](https://ravengrade.com/kharmaluts/) | Commercial, paid ($149–199) | Real film spectral/colorimetry data, used on studio productions. Several third-party sites advertise these as "free download" — those are not the official source and should be treated as a piracy/malware risk, not a legitimate free release. |
| [Dehancer](https://www.dehancer.com/learn/article/lut) | Commercial plugin | Not a LUT pack — a paid film-emulation plugin. Can export a `.cube` from your grade, but the export excludes grain/halation/bloom/vignette, so it isn't a full substitute for the plugin itself. |
