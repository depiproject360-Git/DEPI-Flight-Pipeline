# Flight graduation defense presentation

Prepared for the DEPI flight project team on 1 December 2026.

## Branded Arabic and English editions

- [Arabic presentation with DEPI and AMIT logos](depi_flight_graduation_defense_ar_branded.pptx)
- [English presentation with DEPI and AMIT logos](depi_flight_graduation_defense_en_branded.pptx)

Both editions retain the same 22-slide structure, editable diagrams/tables, benchmark figures and original Power BI captures. The English edition also translates all speaker cues into English and uses left-to-right text. The Arabic DEPI lettering within the official logo is preserved in both editions.

Authentic logos were retrieved on 1 December 2026 from the official sites: [DEPI logo](https://depi.gov.eg/assets/images/proAr.png), referenced by the initiative's website header, and [AMIT logo](https://amit-learning.com/brand/AMIT-Logo.svg), referenced by AMIT Learning's website. Full marks appear on the cover and in the shared footer master. Their proportions and original colors are preserved. Source URLs are also included in native cover notes.

The original unbranded Arabic deck is retained. Both new editions were opened/rendered in PowerPoint, checked for text fit and package integrity, and reviewed visually. The English slide text and notes were checked for untranslated Arabic. These checks do not execute the data pipeline.

Open `depi_flight_graduation_defense_ar.pptx` in Microsoft PowerPoint. The 22-slide Arabic deck contains editable text, tables and pipeline/roadmap diagrams, plus actual Power BI screenshots. Use **Presenter View** or the **Notes** pane for Egyptian Arabic speaking cues and per-slide source references. Slides 21–22 are discussion appendices. Allow approximately 18–22 minutes and rehearse to fit the committee's slot.

The input evidence is the flight component README, booking portal guide, actual Airflow DAG, analytics and Power BI documentation, and `docs/scale_validation_v03.json`. The scale run is a dated synthetic local benchmark of one million bookings, separate from the operational snapshot. Its 86.32-second application time does not establish Kafka throughput, multi-node speedup, terabyte capacity or production availability. The report uses imported snapshots rather than live streaming. The operational screenshot shows the Kafka source selected and rounded card values, as observed on 1 December; creating the deck did not run a new pipeline or refresh the report.

The presentation is standalone and does not need Docker, Python, Talend or the PBIP project to open. Dashboard pictures are static evidence inside the slides. Use the actual project on the owner's computer for an interactive demo. The editable master contains recurring footer branding and native page numbers. No team-member authorship was assumed.

`assets/` preserves the full original report captures and cover illustration. The cover was generated with the built-in ImageGen tool using this concept: a passenger jet formed partly from luminous data particles above data streams, navy/cyan/gold palette, dark space for editable title, no text or airline logos. It is an illustration, not a photograph of a real flight.

Validation: saved and rendered with installed PowerPoint, every slide visually reviewed, PPTX package integrity checked, source/benchmark totals reconciled, and all 22 native notes inspected. These are presentation checks, not a new pipeline test run.
