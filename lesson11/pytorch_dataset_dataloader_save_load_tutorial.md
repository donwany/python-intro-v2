# PyTorch Tutorial: Dataset, DataLoader, Saving and Loading Models

In this hands-on tutorial, we will build a simple **BMI prediction model using PyTorch**. You will learn how to prepare data, create a custom Dataset, load data in batches, train a neural network, save the trained model, and load it later for predictions.

## Learning objectives

1. Understand PyTorch `Dataset` and `DataLoader`.
2. Create a custom dataset.
3. Load data in batches.
4. Train a neural network using a DataLoader.
5. Save a trained model.
6. Load a saved model and make predictions.

---

## 1. Install and import dependencies

```bash
pip install torch numpy matplotlib
```

Import the required libraries:

```python
import torch
import torch.nn as nn
import numpy as np
import matplotlib.pyplot as plt
from torch.utils.data import Dataset, DataLoader

print("PyTorch version:", torch.__version__)
```

## 2. Understanding Dataset and DataLoader

### Dataset

A Dataset stores and organizes your data. It defines how individual samples are retrieved.

### DataLoader

A DataLoader takes the Dataset and organizes samples into batches. It can also shuffle the data.

| Dataset | DataLoader |
|---|---|
| Stores/references data | Loads data for iteration |
| Retrieves individual samples | Retrieves batches of samples |
| Implements `__len__()` | Uses a batch size |
| Implements `__getitem__()` | Supports shuffling and batching |

Conceptually, the flow is:

```text
Raw data
   |
   v
Dataset
   |  retrieves individual samples
   v
DataLoader
   |  groups samples into batches
   v
Training loop
```

## 3. Create a sample BMI dataset

Suppose we have the following data:

| Height (m) | Weight (kg) | BMI |
|---:|---:|---:|
| 1.60 | 55 | 21.48 |
| 1.65 | 60 | 22.04 |
| 1.70 | 65 | 22.49 |
| 1.75 | 75 | 24.49 |
| 1.80 | 80 | 24.69 |
| 1.85 | 90 | 26.30 |
| 1.90 | 95 | 26.32 |
| 1.95 | 100 | 26.30 |

BMI is calculated using:

\[
BMI = \frac{Weight}{Height^2}
\]

Create the input features and target values:

```python
# Input features: Height and Weight
X = torch.tensor([
    [1.60, 55.0],
    [1.65, 60.0],
    [1.70, 65.0],
    [1.75, 75.0],
    [1.80, 80.0],
    [1.85, 90.0],
    [1.90, 95.0],
    [1.95, 100.0]
], dtype=torch.float32)

# Target: BMI
y = torch.tensor([
    [21.48],
    [22.04],
    [22.49],
    [24.49],
    [24.69],
    [26.30],
    [26.32],
    [26.30]
], dtype=torch.float32)
```

Here:

- `X` contains our input features.
- `y` contains the target values we want our model to predict.

## 4. Create a custom Dataset class

PyTorch allows us to create custom datasets by inheriting from `torch.utils.data.Dataset`.

There are two important methods:

- `__len__()`: Returns the number of samples.
- `__getitem__()`: Returns an individual sample.

```python
class BMIDataset(Dataset):

    def __init__(self, X, y):
        self.X = X
        self.y = y

    def __len__(self):
        return len(self.X)

    def __getitem__(self, index):
        return self.X[index], self.y[index]
```

Instantiate the dataset:

```python
dataset = BMIDataset(X, y)

print("Dataset size:", len(dataset))

# Retrieve the first sample
features, target = dataset[0]

print("Features:", features)
print("Target:", target)
```

Expected output:

```text
Dataset size: 8
Features: tensor([ 1.6000, 55.0000])
Target: tensor([21.4800])
```

When you execute `dataset[0]`, PyTorch calls `__getitem__(0)` and returns the first height, weight, and corresponding BMI.

## 5. Create a DataLoader

Use DataLoader to organize the dataset into batches:

```python
dataloader = DataLoader(
    dataset,
    batch_size=2,
    shuffle=True
)
```

Parameters:

| Parameter | Description |
|---|---|
| `dataset` | Dataset to load |
| `batch_size=2` | Two samples per batch |
| `shuffle=True` | Randomize sample order |

Inspect the batches:

```python
for batch_X, batch_y in dataloader:

    print("Features:")
    print(batch_X)

    print("Targets:")
    print(batch_y)

    print("----------------")
```

With eight samples and a batch size of two, we get four batches.

**Important:** Because `shuffle=True`, the samples may appear in a different order each time.

## 6. Build a neural network

We will create a neural network that predicts BMI from height and weight.

Architecture:

```text
Input layer: 2 features (Height, Weight)
          |
          v
Hidden layer: 8 neurons + ReLU
          |
          v
Output layer: 1 neuron (Predicted BMI)
```

PyTorch implementation:

```python
class BMIModel(nn.Module):

    def __init__(self):
        super().__init__()

        self.network = nn.Sequential(
            nn.Linear(2, 8),
            nn.ReLU(),
            nn.Linear(8, 1)
        )

    def forward(self, x):
        return self.network(x)
```

Create the model:

```python
model = BMIModel()

print(model)
```

## 7. Train the model using DataLoader

We will use:

- Loss function: Mean Squared Error (MSE).
- Optimizer: Adam.
- Learning rate: 0.01.
- Epochs: 200.

```python
# Initialize model
model = BMIModel()

# Loss function
criterion = nn.MSELoss()

# Optimizer
optimizer = torch.optim.Adam(
    model.parameters(),
    lr=0.01
)

# Training loop
epochs = 200

for epoch in range(epochs):

    total_loss = 0

    for batch_X, batch_y in dataloader:

        # Forward pass
        predictions = model(batch_X)

        # Calculate loss
        loss = criterion(predictions, batch_y)

        # Clear previous gradients
        optimizer.zero_grad()

        # Backpropagation
        loss.backward()

        # Update weights
        optimizer.step()

        total_loss += loss.item()

    if (epoch + 1) % 20 == 0:
        print(
            f"Epoch [{epoch+1}/{epochs}], "
            f"Loss: {total_loss / len(dataloader):.4f}"
        )
```

### What happens during training?

1. DataLoader provides a batch of samples.
2. The neural network generates predictions.
3. The loss function calculates prediction errors.
4. Backpropagation calculates gradients.
5. Adam updates the model weights.
6. The process repeats for the next batch.

## 8. Save the trained model

After training, save the model so that you do not have to train it again every time.

PyTorch commonly recommends saving the model's `state_dict`:

```python
# Save model weights
torch.save(
    model.state_dict(),
    "bmi_model.pth"
)

print("Model saved successfully!")
```

This creates a file named:

```text
bmi_model.pth
```

### What is a state_dict?

A `state_dict` is a Python dictionary containing the model's learnable parameters, such as weights and biases.

```python
print(model.state_dict())
```

It contains entries corresponding to the layers in the neural network.

## 9. Load the saved model

Imagine you shut down your computer, open a new notebook, and want to use your previously trained model. You do not need to train it again.

First, recreate the model architecture:

```python
loaded_model = BMIModel()
```

Then load the saved weights:

```python
loaded_model.load_state_dict(
    torch.load(
        "bmi_model.pth",
        map_location="cpu",
        weights_only=True
    )
)
```

Set the model to evaluation mode:

```python
loaded_model.eval()

print("Model loaded successfully!")
```

Important functions:

| Function | Purpose |
|---|---|
| `torch.save()` | Saves model weights |
| `torch.load()` | Loads saved weights |
| `load_state_dict()` | Applies weights to the model |
| `eval()` | Switches to evaluation behavior |

**Note:** The `BMIModel` class definition must be available when loading the weights. The `.pth` file stores the parameters, not the Python class definition.

## 10. Make predictions with the loaded model

Let's predict BMI for someone who is:

- Height: 1.75 meters
- Weight: 78 kilograms

```python
# New input
new_person = torch.tensor(
    [[1.75, 78.0]],
    dtype=torch.float32
)

# Disable gradient calculation
with torch.no_grad():

    prediction = loaded_model(new_person)

print("Predicted BMI:", prediction.item())
```

The prediction should be approximately around the BMI calculated from the formula, although the neural network's prediction may differ.

For comparison:

```python
actual_bmi = 78 / (1.75 ** 2)

print("Calculated BMI:", actual_bmi)
```

## 11. Complete workflow

```text
1. Prepare data
       |
       v
2. Create Dataset
       |
       v
3. Create DataLoader
       |
       v
4. Build neural network
       |
       v
5. Train model
       |
       v
6. Save model (state_dict)
       |
       v
7. Recreate model architecture
       |
       v
8. Load saved weights
       |
       v
9. Make predictions
```

## 12. Student exercises

Try these exercises to reinforce your understanding:

1. What is the primary purpose of a PyTorch Dataset?
2. What does `batch_size=4` mean?
3. What does `shuffle=True` do?
4. What does `model.state_dict()` contain?
5. Why do we call `model.eval()`?

### Suggested answers

1. A Dataset defines how individual samples are stored and retrieved.
2. The DataLoader groups four samples together in each batch, except possibly the last batch.
3. Shuffling randomizes sample order when iterating through the DataLoader.
4. The state dictionary contains the model's parameters and registered buffers.
5. Evaluation mode changes the behavior of layers such as Dropout and BatchNorm.

## 13. Additional challenge

Modify the example to:

1. Increase the hidden layer from 8 to 16 neurons.
2. Change the batch size from 2 to 4.
3. Train for 500 epochs.
4. Save the model as `bmi_model_v2.pth`.
5. Load the model in a separate Python script.
6. Predict BMI for five new people.

## Teaching takeaway

**Dataset and DataLoader** help you manage and feed data efficiently, while **saving and loading model weights** allows you to reuse trained neural networks without repeating the training process.

> Practical note: This is a small instructional dataset. A real predictive model should use a larger, representative dataset, appropriate preprocessing, and separate training and validation/test data. The BMI values above are rounded, so predictions and training results will vary.
