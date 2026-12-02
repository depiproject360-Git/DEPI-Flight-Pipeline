# Flight project portability review 27 November 2026

## Scope and current results

The delivery contains the flight component, its bilingual portal, saved Power BI definitions, Talend standalone job and libraries, recorded weather, analytics exports, eight recorded runtime images and six consistent storage snapshots. Unrelated media, video and sales applications in the parent repository are outside this flight delivery. The source is taken from saved working-tree files, including the existing Power BI source-filter adjustment; unsaved editor/application buffers cannot be captured.

The full original workflow `scheduled__2026-11-26T00:00:00+00:00` succeeded on **27 November 2026, 10:55:23–11:19:46 UTC** (12:55–13:19 Cairo). All six tasks passed. Independent checks verified eight table counts, eight foreign keys, seed reconciliation, eight CSV SHA-256 hashes, and confirmed/cancelled portal bookings through Kafka, HDFS/Hive, Spark and PostgreSQL.

Published snapshot: **20261127T111803192504Z**, containing **15,741 bookings**, **3,928 cancelled**, **EGP 2,673,700** simulated collected fares, and **14,948** weather-matched/complete-detail bookings. These are frozen publication values; continuous event generation can add later records before or after capture. Runtime volumes retain their own stopped snapshot timestamp in `volume_snapshot.json`.

Nine reference/weather tests and seven portal integration tests passed again. Weather tests use controlled fixtures/replay, not a fresh external API acquisition. The portal tests use an isolated database. The original services were checked healthy before snapshot work; taking the snapshot temporarily stops the stack and the capture procedure restarts it afterward.

## D drive and path checks

The actual path-preparation block from `portable/start_portable.ps1` was exercised in two locations on D, including a relocation with spaces, Arabic text and an ampersand. Power BI `AnalyticsFolder`, Talend `reference_dir`, every Compose bind path and absence of build entries were checked. JSON reads now explicitly use UTF-8, including the saved installation receipt, so Arabic paths survive reading and subsequent relocation. PowerShell syntax checks passed.

This is a path-rebasing test on this host, not a new full engine restore on a second physical computer. Earlier complete isolated-volume restore, restart, Kafka delivery and six-task analytics tests are recorded in the portable README. A newly installed teammate must still meet Docker/WSL, Linux amd64, memory, disk and port requirements. Power BI Desktop and Talend Studio were not freshly operated through their GUIs in this review.

## Delivery and integrity

The archive has current source files, an explicitly timestamped stopped-volume snapshot, a file inventory with SHA-256 hashes, and the recorded image configuration/layers. Existing image bytes are reused from the previously verified release; the image payload is read from the base and checked against its recorded hash as part of the effective base-plus-update manifest. The old release remains unchanged. Each volume archive is checked for TAR readability; unchanged Hive client jars may reuse identical bytes only after comparing them with the stopped source volume.

Because neither source drive had enough room for a second full runtime archive, the final delivery uses the unchanged BASE ZIP plus a small UPDATE ZIP. The update replaces saved source, current volume snapshots and analytics exports, and supplies a new complete manifest. Unchanged image bytes and Hive jars come from the verified base. Send both archives and TEAM_INSTALLER.zip; extract the installer beside them, then run INSTALL_PROJECT.cmd. It verifies both archive hashes, refuses an existing destination, extracts base then update into a new D:\DEPI_Flight_Project, and verifies the resulting complete manifest. It does not require a duplicate joined archive.

The receiving computer does not need Python or 7-Zip to install the archives: Windows PowerShell is sufficient. Allow space for both archives, extracted files and Docker data; **50 GB free** is a practical starting recommendation for this educational stack, with additional space as data grows. Putting source files on D does not automatically relocate Docker's virtual disk from C.

The installer was exercised against small base/update fixtures: replacement order and the installed verification command passed; an existing destination and a corrupted archive were correctly rejected. The actual large combined contents are validated against the full effective manifest without making a second 3.4 GB copy on the space-constrained source host.

Open `README_FIRST.html` after extraction. Run `VERIFY_PACKAGE.cmd` before installation, then `START_PROJECT.cmd`. A complete existing installation is reused rather than overwritten. `REFRESH_ANALYTICS.cmd` now waits up to 3,600 seconds by default and explains that a waiting timeout does not cancel the DAG. Power BI still requires Desktop Refresh and saving after publication.

## Document handoff and limits

The new Arabic project/tools guide has 12 visually checked pages in both Word and PDF. The package also includes the existing team handbook and six member defense briefs. Installation references were checked against official Docker and Microsoft documentation on 27 November 2026; packaged image versions remain fixed by inventory rather than silently upgraded.

The package is a local educational demonstration with synthetic bookings and simulated payments. It has no production airline connection, real payment capture, public user authentication or multi-machine availability guarantee. Small-file accumulation remains a performance concern; the current full workflow took approximately 24 minutes. The CSV publisher's 100,000-row table guard also limits unattended growth. A Git push backs up source definitions, not live Docker volume state.

See [the Arabic project/tools guide](project_tools_and_portability_ar.md), [the portable contract](../portable/README.md) and [the team handbook](team_handbook_ar.md).
