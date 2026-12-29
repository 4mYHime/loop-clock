# Loop Clock

Two GIFs each run for 650 ms. One has an extra frame. The other shows every pose for the right number of frames but holds the last one too long. Deleting the last frame from both breaks one of them.

| Target | Duplicate endpoint | Longer final delay | Missing phase |
|---|---|---|---|
| ![Reference dial](samples/regular.gif) | ![Extra frame at the wrap](samples/echo.gif) | ![Double delay at the wrap](samples/hold.gif) | ![Midpoint absent](samples/gap.gif) |
| 12 frames · 600 ms | 13 frames · 650 ms | 12 frames · 650 ms | 11 frames · 600 ms |

**An agent should measure before suggesting a repair.** Browser playback may change delays. Use [the decoded timing and angle traces](samples/results.json) when comparing the four loops. The cyan marker moves clockwise on a ring of radius 63 pixels. Each step should take 50 ms and turn 30 degrees. One control repeats the exact bytes from the second animation without declaring uniform movement. The only supported verdict for that case is REVIEW.

## Run the two independent checks

The Python experiment reads the exported GIFs. The Knolo run checks the rules used to interpret those measurements. Both operate locally. Install dependencies first if needed. Tested on macOS with Node 25.5, Python 3 and Pillow 11.3. The scripts use Node's permission model. Use a recent Node 22.13+ release or Node 24+.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --ignore-scripts --no-audit --no-fund
.venv/bin/python dial.py
.venv/bin/python replay.py
```

The first command after installation decodes five GIFs, checks their actual frame delays, locates the marker in composited pixels, measures every outgoing step including the wrap, and exercises 15 extra controls. Three deliberate defects should read FAIL. The script exits successfully only when it diagnoses those defects correctly. Use `dial.py --generate` in a scratch copy to recreate the fixtures.

The second script starts a local @knolo/mcp 0.2.4 stdio server in an empty temporary directory. It mounts the pinned V5 image, issues five top-hit queries and a control query, exports redacted receipts, then runs verify and cite with @knolo/cli 6.2.11. It also replays the five shipped bundles. To keep fresh redacted proofs, add `--save my-run` with a new directory name. Fresh receipt IDs can differ.

## Try a single export

After installation, compare two diagnoses of a byte-identical file.

```sh
.venv/bin/python check_loop.py samples/echo.gif
.venv/bin/python check_loop.py samples/echo.gif --uniform
```

The first run returns REVIEW. With the explicit motion requirement, the second run returns FAIL and identifies frame 12, the zero-based index of the extra pose. Try `samples/hold.gif` with the same flag. Removing its last pose would break the loop. The tool reports a delay error instead.

Each JSON result names the measured outliers, a proposed edit, the relevant note and its replayed receipt. The checker reruns both CLI commands and compares their JSON with the published outputs before printing a recommendation. Run `.venv/bin/python test_check.py` for the decoded controls, including all twelve possible missing poses. A successful run means inspection finished. Read the verdict before acting.

## Gate a pair of exports in CI

Compare a known-good reference and a candidate from the same calibration dial. Declare the intended motion explicitly on **each run**. The filenames and the saved report never supply that decision.

```sh
.venv/bin/python compare.py samples/regular.gif samples/gap.gif --uniform --recheck samples/comparison.json
```

Expect **exit 1** with a JSON report. Both clips run for 600 ms. The candidate has one fewer frame. Frame 5 dwells for 100 ms and jumps about 60 degrees. Read the [saved comparison](samples/comparison.json) alongside the [reference rule](proof/dialreplay.verify.txt) and [candidate rule](proof/phasehole.verify.txt).

| Exit | Meaning | Next step |
| --- | --- | --- |
| 0 | PASS | Both conform to the uniform motion test. |
| 1 | FAIL | The baseline passes and the candidate has a recognized defect. Inspect the candidate's outliers. |
| 2 | REVIEW | Check the contract, baseline or unrecognized trace. A command-line usage error also exits 2, without a report. |
| 3 | No report | Check the input files, local verification and any saved comparison. See stderr. |

To save your own evidence, omit `--recheck` and redirect stdout to a **new** JSON file. Keep the process exit status. To replay, supply the original two GIFs in order, the same flags and `--recheck` followed by that JSON file. A matching replay returns the original verdict, even if the verdict is FAIL. Never redirect output over the file you are checking.

The report contains the SHA-256 of each measured GIF, measurements, both rule citations and the pack pin. It excludes the filenames and image data. Replaying reruns both measurements and the Knolo verification and citation commands for each side. It compares JSON values while ignoring key order and formatting. A renamed export can replay. A different encoding can pass the motion test but still differ from the saved evidence. Receipts verify the retrieved rules. The comparison is a reproducible local observation, with no attestation of who provided the inputs or intended the motion.

Run `.venv/bin/python -m unittest discover -v` to exercise the single-file and pair workflows, including all four exit codes.

## A worked example

The gap fixture takes 600 ms. Its largest measured step is about 60.38 degrees. That transition takes 100 ms, so a check on mean angular speed alone can miss the error. With an explicit uniform-motion requirement, look up **phasehole**. Restore the missing pose on the arc and split that delay into two equal delays. For the two 650 ms cases, the angle of the wrap distinguishes them. The agent can recommend dropping the final duplicate for **endpointecho** or shortening the final delay for **clockstretch**. Neither script edits a user's files during inspection.

| Measurement or question | Rule in the image | Receipt |
|---|---|---|
| How should decoded pixels be measured? | [dialreplay](notes/workflow/SKILL.md) | [verify](proof/dialreplay.verify.txt) |
| Final step is zero | [endpointecho](notes/endpoint/SKILL.md) | [verify](proof/endpointecho.verify.txt) |
| Final step is ordinary but slow | [clockstretch](notes/hold/SKILL.md) | [verify](proof/clockstretch.verify.txt) |
| A pose is missing despite a correct period | [phasehole](notes/cadence/SKILL.md) | [verify](proof/phasehole.verify.txt) |
| Creative intent is unknown | [motioncontract](notes/limits/SKILL.md) | [verify](proof/motioncontract.verify.txt) |

For a quick offline check after installing the Node dependencies, run the two commands below. Compare the [verification](proof/phasehole.verify.txt) and [citation](proof/phasehole.cite.txt). An integrity receipt covers retrieval from the pinned notes. It cannot establish that a given GIF has a defect. The pixel measurements and the declared motion contract address that question separately.

```sh
./node_modules/.bin/knolo receipt verify proof/phasehole.json --pack dial.v5
./node_modules/.bin/knolo receipt cite proof/phasehole.json --pack dial.v5
```

## Pin and scope

The shipped image was built by @knolo/box 0.1.2 from only the five original files under [notes](notes), using @knolo/core 6.2.4 with the box reader policy. No memory or transcripts were supplied. Use the shipped bytes for the shipped receipts. A fresh build can change the pin.

- SHA-256 `33f0b28ed3a0542c4d6f40df7a5e027b0d29062ed7297efffb518f39a5a168f3`
- State root `sha256-7ae274e424c9e6ae793bc9cc13248ca99a53ff93505c7cce16dc0ec073ceaa4b`

This diagnostic targets only the included calibration dial. Eased motion, occluded markers, multiple revolutions and intentional pauses need their own tests. Codex, an AI agent, created the original notes, synthetic examples and test scripts. Dependencies retain their respective licenses.

## License

The original scripts, five synthetic GIFs, knowledge notes, packed image and example outputs are available under [Apache-2.0](LICENSE). This is a standalone Lane 3 entry for the [Knolo challenge](https://github.com/HiveForensics-AI/knolo-core/issues/294).
