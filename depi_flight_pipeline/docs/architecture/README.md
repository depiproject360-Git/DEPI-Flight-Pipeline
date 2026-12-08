# Rahhal architecture submission

Version 1.0, 8 December 2026. Prepared for the DEPI initiative review using the
supplied Architecture Document template. The architecture records the implemented
booking/event/analytical stack, Azure VM deployment, Power BI Service, six-member
workstream allocation, data contracts, operational controls and validation limits.

- [Architecture document (Word)](rahhal_architecture_documentation.docx)
- [Architecture document (PDF)](rahhal_architecture_documentation.pdf)
- [Readable architecture source](architecture_source.md)
- [Azure deployment and operating instructions](../../deployment/azure/README.md)
- [Public source](https://github.com/depiproject360-Git/DEPI-Flight-Pipeline)

Ahmed Mosaad is Team Leader; Rawan Wahby owns Power BI. Ahmed Sayed owns ingestion,
Fathy Ebrahim processing, Ebrahim Nawara workflow/ETL, and Engy Abdelwahab quality
and documentation. This is delivery responsibility allocation, not a historical
commit-attribution or signed approval record.

The source and architecture exclude private credentials and runtime data. A fresh
clone still requires the documented tools, Talend standalone export and independent
environment configuration. Cloud hosting, report refresh and GitHub publication
are separate operations. After the 8 December credential rotation, update Power BI
source credentials before its next refresh.
