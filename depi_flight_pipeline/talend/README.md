# Booking reference ETL and Talend import

Maintained for the DEPI flight team. This component validates and normalizes the
synthetic booking reference, including unique booking IDs, foreign keys to the
passenger/flight/ticket/payment CSVs, ISO timestamps, status, nonnegative fare and
the EGP currency. The nine-column input is deliberately unquoted CSV; quoted
fields are rejected instead of parsed incorrectly. Invalid input fails the job.

`FlightReferenceETL.java` contains the transformation. The compiled
Java 11-compatible `flight_reference_etl.jar` is retained for independent tests.
Airflow now runs the Studio-exported job with the container Java 17 JRE, producing
`outputs/analytics/booking_prepared.csv` and an audit file. Spark's mart reads this
prepared file. See the dated Studio and runtime verification below.

`process/flight_reference_etl_0.1.item` and `.properties`, also included in
`flight_reference_etl_import.zip`, define a Talend Standard Job with a native
`tJava` component. The exact transformation method is embedded, so no external
custom jar is required in Studio. Context variables `reference_dir` and
`output_dir` select the source and output folders.

The archive also includes a synthetic `talend.project` descriptor and the job's
author reference. Studio 8.0.1 rejected the earlier archive without that descriptor
with "Cannot find the associated project file". No local user settings or
credentials are copied into the archive. Regenerate it with the command below;
archive/XML checks do not establish a successful Studio import or execution.
The process also supplies job-level `parameters`: the previous minimal process
omitted them, causing Studio 8.0.1's context-script migration to throw a
NullPointerException and remove the incomplete imported item (observed in the
local Studio log on 25 November 2026).

## Rebuild

Use JDK 11 or later, with the JDK tools on PATH, from the flight component root:

```powershell
javac --release 11 -d .\outputs\talend_classes .\talend\FlightReferenceETL.java
jar cf .\talend\flight_reference_etl.jar -C .\outputs\talend_classes .
java -cp .\talend\flight_reference_etl.jar FlightReferenceETL .\data .\outputs\analytics
```

From the repository root, regenerate the Studio archive after editing Java:

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/talend/build_talend_job.py
```

The checked-in small jar is a deliberate local runtime deliverable. It contains
the compiled class only, with no secrets or external libraries. Rebuild it after
changing the source. `build_talend_job.py` uses Python's standard library only.

## Studio setup and verification workflow

### Windows preparation and launch

Maintained for the DEPI team. From the repository root, prepare the import ZIP
and ignored local directories without needing Studio installed:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\start_talend_studio.ps1 -PrepareOnly
```

To launch an existing Studio installation, pass its actual executable and a JDK
supported by that exact Studio release (the Java 11 bytecode target of our ETL
does not establish which JDK the Studio application requires):

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\start_talend_studio.ps1 -StudioExe 'D:\Talend\Studio\Talend-Studio-win-x86_64.exe' -JdkHome 'D:\Java\jdk'
```

The two installation paths above are examples, not discovered installations.
The helper checks Java and javac, sets Java only for the launched process and
uses `outputs/talend_workspace` as its local workspace. It does not download
Studio, supply a license, or accept a license agreement.

1. In Studio, create/select a local project such as `DEPI_FLIGHT` where the
   installed edition supports local projects; complete any required licensed
   setup using your own access.
2. Right-click **Job Designs**, choose **Import Items**, then select archive
   `talend/flight_reference_etl_import.zip`. Import `flight_reference_etl`.
3. Open the job and verify the Default context: `reference_dir` points to this
   component's `data` folder; `output_dir` points to `outputs/studio_validation`.
   The regenerated archive supplies these absolute paths for this computer.
4. Inspect `tJava_1`, then **Run**. Expect exit code 0 and
   `VERIFIED reference ETL: 4 unique bookings with valid foreign keys`.
5. From the repository root, independently reconcile the generated CSV and audit:

   ```powershell
   .\.venv\Scripts\python.exe depi_flight_pipeline/talend/validate_studio_output.py
   ```

6. Right-click the job, choose **Build Job**, choose a standalone job and export
   it to `outputs/talend_build`. Run the exported Windows launcher with the same
   context paths and supported JDK, then repeat the readback check. Preserve both
   console logs under `outputs/studio_validation` with the build output.

The validation script uses Python's standard library. It fails if output is
missing, columns or normalized records differ, IDs are duplicated, or audit
counts differ. It checks output contents; only the accompanying Studio/build
logs establish which application produced them. The validation output directory
is separate from `outputs/analytics` so this check does not replace the saved
Spark/PostgreSQL/Power BI snapshot. Qlik Cloud account profile URLs are not
desktop Studio installations and do not run this Studio import archive.

In an available licensed Talend Studio, choose **Import Items**, select the ZIP,
import the job, set its two context paths, inspect `tJava`, and Run. Expect four
accepted rows and no rejections. Compare its CSV with the Java output, then Build
Job as a standalone job and retain its execution log. Studio 8.0.1 import, execution and standalone export were subsequently verified
on 25 November 2026 as detailed below. XML parsing and reference tests remain
separate checks.

Talend Open Studio was retired from official distribution on 31 January 2024:
[Qlik notice](https://www.qlik.com/us/products/talend-open-studio).
Use an existing entitled Studio installation or an official Qlik trial; do not
substitute a third-party executable and call it a verified Talend runtime.
See [standalone builds](https://help.qlik.com/talend/en-US/studio-user-guide/8.0-R2026-09/building-job-as-standalone-job).

## Studio and standalone verification on 25 November 2026

Talend Open Studio for Big Data 8.0.1.20211109_1610 imported the corrected
archive and ran the job on Windows with Temurin JDK 11.0.33.10. The Studio
console reported four valid bookings. The exported Windows standalone launcher
also exited 0; `validate_studio_output.py` reconciled all four records and the
audit (accepted=4, rejected=0). Its log is retained in
`outputs/studio_validation/standalone_execution.log`.

### Airflow uses the exported Studio job

Build **Standalone Job** in Studio with **Shell launcher: All**, context
**Default**, to `outputs/flight_reference_etl_0.1.zip`. Extract it into
`outputs/talend_build/`, preserving the sibling `flight_reference_etl/` and
`lib/` directories. The start helper extracts the archive if the job jar is
missing. After rebuilding in Studio, re-extract the new archive before restarting
or triggering the DAG; an existing extracted job is not replaced automatically.

Compose mounts that extracted export read-only at `/opt/airflow/talend_build`.
`prepare_booking_reference` runs `scripts/run_talend_reference.sh`, which executes
the exported job class with its packaged libraries and overrides `reference_dir`
and `output_dir` with container paths. It uses the container Java 17 runtime.
There is no fallback to the handwritten reference jar if the export is missing.
The handwritten jar remains available for independent reference tests.

The export is generated and ignored by Git; a fresh clone must build it in
Studio before starting this full configuration. Studio/Windows verification does
not by itself establish a successful Airflow or Linux execution.

The exported class was also executed successfully inside the Airflow Linux
container on 25 November 2026 with the wrapper and container contexts. It printed
four verified bookings. The Airflow DAG import-error check reported no errors.
Full DAG execution is recorded separately in the runtime verification report.
