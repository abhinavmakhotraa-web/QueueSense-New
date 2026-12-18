# Synthetic training data (local only)

Training CSVs are not committed to this repository. If the original synthetic dataset is available, place `intake_train.csv` and `train_labels.csv` in this directory before running `python train_model.py`.

Never place real, identifiable, or confidential patient information here. Without those files and a compatible trained model artifact, QueueSense runs in rules-fallback mode.
