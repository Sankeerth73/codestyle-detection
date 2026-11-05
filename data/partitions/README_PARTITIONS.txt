Dataset partition manifest
==========================
Source: codestyle-detection(1).zip/data/codenet_final_150.csv
Source CSV SHA-256: 64341b9af81ffad15d05267e752025451498bd816ff24fcaad0511f04a34216b
Allocation method: Python random.Random(20261105).shuffle(sorted(non_pilot_problem_ids)); first 26 IDs assigned to additional calibration, remaining 100 to held-out evaluation. Each output sorted by problem_id for readability.
Pilot IDs: derived from pilot/pilot_human.jsonl (24 unique). Verified identical submission ID and SHA-256 with main dataset records.
Pilot 24 + additional calibration 26 = total calibration 50; evaluation 100; all disjoint at problem ID level.
Calibration includes previously used pilot problems. This may introduce development/calibration bias; do not use any pilot problems in held-out evaluation.
All 150 human code records have source SHA-256 matching the CSV and each code string, and validation_status=PASS; PASS reflects provided sample tests and does not prove universal correctness.
All input / output test paths are relative to project root; some assets are nested within data/week1_human_dataset_complete.zip in the supplied archive.
Partitions were created without viewing full-scale detector scores and should remain frozen for final evaluation.
Files:
  pilot_24.csv; additional_calibration_26.csv; calibration_total_50.csv; evaluation_100.csv; master_partition_manifest_150.csv
  additional_calibration_26.jsonl; calibration_total_50.jsonl; evaluation_100.jsonl (human code records)
Do not assume AI solutions are included in these JSONLs; these are only human-written solutions.
