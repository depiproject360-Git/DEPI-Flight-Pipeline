# Rahhal graduation defense — Azure edition

Prepared on 8 December 2026 using the supplied **Azure Data Engineering – Graduation Project** PowerPoint template. The deck retains its theme, slide size, typography, colors and layout patterns; additional slides reuse those patterns.

- [Editable PowerPoint](rahhal_graduation_defense.pptx)
- [PDF backup](rahhal_graduation_defense.pdf)
- [Arabic rehearsal guide](speaker_guide_ar.md)
- [Arabic rehearsal guide in Word](speaker_guide_ar.docx)
- [Complete Egyptian Arabic team leader guide in Word](team_leader_complete_guide_ar.docx)
- [Complete team leader guide PDF](team_leader_complete_guide_ar.pdf)

The complete team leader guide starts with Ahmed Mosaad's speaking slides, followed by the project roadmap, a five-figure architecture walkthrough, a worked booking/cancellation example, tool choices, Docker/Azure deployment, operation, recovery and defense questions. It contains 25 reviewed pages and uses the 8 December 2026 architecture baseline; its illustrative booking example is separate from the recorded cloud snapshot.

The 20 slides take approximately 19–20 minutes before questions. Slide text is English. Every slide includes its presenter name and Arabic speaker notes, timing, handoff cues and evidence references. In PowerPoint, use **View → Notes** to rehearse, or **Slide Show → Use Presenter View** when presenting.

| Presenter | Slides | Responsibility in this presentation |
| --- | --- | --- |
| Ahmed Mosaad | 1–5, 16, 20 | Introduction, architecture direction, Azure and live demonstration |
| Ahmed Sayed | 6–8 | Runtime tools, data flow and event ingestion |
| Fathy Ebrahim | 9–11 | Spark processing, scale benchmarks and dimensional model |
| Ebrahim Nawara | 12–13 | Talend, Airflow, publication and recovery |
| Rawan Wahby | 14–15 | Power BI model, Service and refresh |
| Engy Abdelwahab | 17–19 | Security, validation evidence, results and lessons |

These are speaking assignments for this deck, rather than a claim about authorship of each repository file. They supersede the older rehearsal sequence for this presentation.

## Individual Egyptian Arabic speaking scripts

Each Word file contains the speaker's slide-by-slide script and timings, technical explanations for rehearsal, handoffs, three anticipated questions with suggested answers, and preparation cues. The explanation and question sections are preparation material, not additional speech to read within the slide timings.

- [Ahmed Mosaad](ahmed_mosaad_script_ar.docx)
- [Ahmed Sayed](ahmed_sayed_script_ar.docx)
- [Fathy Ebrahim](fathy_ebrahim_script_ar.docx)
- [Ebrahim Nawara](ebrahim_nawara_script_ar.docx)
- [Rawan Wahby](rawan_wahby_script_ar.docx)
- [Engy Abdelwahab](engy_abdelwahab_script_ar.docx)
- [All six Word files in one ZIP](team_scripts_ar.zip)

## Evidence and demonstration preparation

The technical baseline is [the architecture source](../../docs/architecture/architecture_source.md). The cloud snapshot checked on 8 December contains 1,075 synthetic operational bookings. The five-million-booking benchmark is a separate local workload. Slide 14 is an editable summary reconstructed from the verified cloud CSV export, rather than a screenshot of Power BI.

Before presenting, start the Azure VM and containers using the root `start srvr.cmd`, open the portal and an existing successful Airflow run, and open the published Power BI report. A full DAG run may take longer than the demonstration slot. Following a portal credential rotation, update the stored Power BI Service source credentials before the next refresh. Imported report data remains viewable while the VM is stopped; a refresh needs the VM running.

Keep credentials and account settings off the projected screen. After the demonstration, use `shutdown srvr.cmd` to stop the stack and deallocate the VM. Retained storage still has an Azure cost.

## Review

All 20 slides were rendered and visually reviewed. Package integrity and layout/font checks passed. The supplied template was not modified, and its masters, layouts and theme were preserved in the editable deck.
