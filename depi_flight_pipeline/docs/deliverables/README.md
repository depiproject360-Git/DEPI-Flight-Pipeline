# Flight project manual

## Current v03 edition

Use the [v03 project and six-member document pack](v03/README.md) for the
29 November review and million-booking scale extension. Previous editions
below retain their dated scope. The operational Power BI snapshot and the
synthetic scale workload remain separate populations.

## Defense edition

Use the [updated v0.2 explanation](defense/flight_project_documents_v0_2.pdf), its
[editable Word](defense/flight_project_documents_v0_2.docx), and the
[six member defense briefs](../../presentations/README.md). These supersede the
original v0.1 explanation for the current implementation. Results and limits are
recorded in the [26 November readiness review](../defense_readiness_20261126.md).

## Defense edition

Use the [updated v0.2 explanation](defense/flight_project_documents_v0_2.pdf), its
[editable Word](defense/flight_project_documents_v0_2.docx), and the
[six member defense briefs](../../presentations/README.md). These supersede the
original v0.1 explanation for the current implementation. Results and limits are
recorded in the [26 November readiness review](../defense_readiness_20261126.md).

## Current team handover guide

Use the 26 November 2026 handbook for current onboarding and development:

- [Arabic PDF for sharing](flight_team_handbook_ar.pdf)
- [Editable Word document](flight_team_handbook_ar.docx)
- [Source handbook and command reference](../team_handbook_ar.md)

It covers the current bilingual booking UI/API, six-task analytics pipeline,
offline restoration, fresh Git setup, program requirements and WSL settings,
Power BI/Talend editing, testing, GitHub collaboration and persistent state.
It distinguishes bundled runtime assets from a source clone and desktop tools.
Earlier manuals below retain their dated historical scope.

The DOCX was built from the Markdown source with explicit Arabic/LTR run
formatting, exported through native Word and rendered using the Windows PDF
renderer. All 17 pages were visually reviewed. The packaged document renderer
was unavailable on this Windows session; no pipeline execution is claimed by
this documentation-only update.

Prepared for the DEPI flight project team and project defense, 23 November 2026.

The manual describes the earlier validated batch/streaming snapshot. A later
[analytics integration](../analytics_integration.md) prepares the previously
missing weather, booking star, Power BI and Talend files. The expanded DAG and
PostgreSQL publication passed; Desktop report review and Studio import/build
remain separate checks. Consult that guide for current status before using the
manual's missing-components statement in a presentation.

- [Editable Arabic Word manual](flight_project_manual_ar.docx)
- [Arabic PDF manual](flight%20project%20manual%20arabic.pdf)
- [Arabic analytics integration addendum in Word](flight_analytics_addendum_ar.docx)
- [Arabic analytics integration addendum in PDF](flight_analytics_addendum_ar.pdf)

The seven-page addendum records the implemented weather, booking star,
PostgreSQL publication, Power BI project and Talend import, including the
successful six-task DAG snapshot and the remaining Desktop/Studio checks.
Its pages were exported with Word and all seven rendered pages were reviewed.

The manual has 34 pages and 32 numbered chapters. It explains the implemented
architecture, Windows and Docker setup, pinned dependencies, service configuration,
batch and streaming code, data dictionaries, validation, troubleshooting,
restart and storage behavior, team discussion responsibilities, a demonstration
runbook, and 21 defense questions with answers.

Its implementation references are the component source, configuration, README,
the current Kafka guide, and retained integration logs. The supplied
`Flight Project Documents v0.1.pdf` and team image provide the original scope
and declared roles. Planned analytics, Power BI, Talend and external sources
are distinguished from implemented and verified behavior.

Open the DOCX in Word to edit it; use its navigation pane and linked contents.
If editing changes pagination, update the table of contents and export a new PDF.
No Python packages are needed to read these deliverables.

Validation: both files were opened and the DOCX was exported with native Word.
All 34 PDF pages were rendered and visually reviewed, including Arabic direction,
tables, commands, pagination and the table of contents. The packaged LibreOffice
renderer was attempted but unavailable on this Windows runtime; Word supplied the
document-to-PDF rendering. Documentation links and `git diff --check` were checked.
The pipeline test results cited are the recorded runs from 23 November 2026;
documentation creation does not represent a new pipeline execution.
# شرح الأدوات والنقل لأجهزة الفريق

- [الدليل الاحترافي PDF](flight_project_tools_and_portability_ar.pdf)
- [نسخة Word القابلة للتعديل](flight_project_tools_and_portability_ar.docx)
- [المصدر النصي](../project_tools_and_portability_ar.md)

إصدار 27 نوفمبر 2026 يشرح دور كل أداة وأسباب اختيارها، ومسار البيانات، ومتطلبات التشغيل والتطوير، والتشغيل من قرص D وحدود اختبار النقل. حزمة التشغيل الكبيرة محفوظة محليًا بصورة منفصلة عن Git.
