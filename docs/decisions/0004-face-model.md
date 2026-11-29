# 0004 Face model and its licence

**Open. Needs the founders.** 2026-11-29.

InsightFace's code is MIT, but its pretrained models, including `buffalo_l` which the spike uses, are for
[non-commercial research only](https://github.com/deepinsight/insightface/blob/master/README.md). An unpaid
pilot is not automatically research.

| Option | For | Against |
|---|---|---|
| Ask InsightFace for a licence (recognition-oss-pack@insightface.ai) | Keeps tested accuracy | Cost and time unknown |
| AuraFace recogniser + YuNet detector | Apache-2.0 and MIT | Untested on our photos; card warns of limited ethnic coverage |
| SFace + YuNet | Apache-2.0 and MIT | Lower accuracy; training-data provenance unsettled |
| AWS Rekognition | Licence settled, no model to run | About $6.63 per 5,000 photos and 300 searches; guest images go to AWS |

Proposal: do not charge anyone while on `buffalo_l`. Keep the engine behind its port, store the model name per
face, and benchmark AuraFace + YuNet on the real wedding photos straight after the event.
