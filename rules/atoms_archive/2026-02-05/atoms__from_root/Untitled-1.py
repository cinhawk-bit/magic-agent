"""
Note: When applying a mask, you filter a subset of records for the left
      and right groups. To make predictions for each group, the class
      that occurs most frequently in that group should be selected as
      the predicted class for all records in that group.
"""

import numpy as np
import pandas as pd


def manual_accuracy(true_labels, predicted_labels): 
    """
    Calculate accuracy by comparing true labels to predicted labels.

    Parameters:
    true_labels (array-like): Actual labels from the dataset.
    predicted_labels (array-like): Predicted labels based on the mode of the group.

    Returns:
    float: The accuracy as the ratio of correct predictions to the total number of predictions.
    """
    correct_predictions = sum(1 for true, pred in zip(true_labels, predicted_labels) if true == pred)
    return correct_predictions / len(true_labels)

def find_best_split(df, categorical_col, target_col):
    """
    Finds the best split for a categorical feature based on the target labels.
    The goal is to divide the categories into two groups (left and right) that maximize the total accuracy.

    Parameters:
    df (pd.DataFrame): The DataFrame containing the data.
    categorical_col (str): The name of the categorical column to split on.
    target_col (str): The name of the target column (categorical).

    Returns:
    tuple: A tuple containing the best split (left and right category groups) and the accuracy of the split.
    """

    # Get unique categories for the categorical column
    sorted_categories = df[categorical_col].unique()

    # Initialize variables to store the best split and best accuracy found so far
    best_split = None
    best_accuracy = 0

    # Loop over all possible ways to split the sorted categories
    for i in range(1, len(sorted_categories)):
        # Define left and right groups of categories
        left_categories = sorted_categories[:i]
        right_categories = sorted_categories[i:]

        # Create boolean masks for rows belonging to left and right category groups
        left_mask = df[categorical_col].isin(left_categories)
        right_mask = df[categorical_col].isin(right_categories)

        # Get true labels for the left and right groups
        left_true = df.loc[left_mask, target_col].values
        right_true = df.loc[right_mask, target_col].values

        # Predict labels by using the most frequent class (mode) for each group
        left_pred = np.full_like(left_true, fill_value=pd.Series(left_true).mode()[0])
        right_pred = np.full_like(right_true, fill_value=pd.Series(right_true).mode()[0])

        # Calculate accuracy for both the left and right groups
        left_accuracy = manual_accuracy(left_true, left_pred)
        right_accuracy = manual_accuracy(right_true, right_pred)

        # Calculate weighted total accuracy for the split
        total_accuracy = (left_accuracy * len(left_true) + right_accuracy * len(right_true)) / (len(left_true) + len(right_true))

        # Update the best split and accuracy if this split is better
        if total_accuracy > best_accuracy:
            best_accuracy = total_accuracy
            best_split = (left_categories, right_categories)

    # Return the best split and corresponding accuracy
    return best_split, best_accuracy

# Practical dataset simulating customer satisfaction classification
data = {
    'service_type': ['Basic', 'Premium', 'VIP', 'Basic', 'Premium', 'VIP',
                     'Basic', 'VIP', 'Premium', 'Basic', 'VIP', 'Basic', 'VIP'],
    'customer_satisfaction': ['Satisfied', 'Dissatisfied', 'Satisfied', 'Dissatisfied',
                              'Satisfied', 'Dissatisfied', 'Satisfied', 'Satisfied',
                              'Dissatisfied', 'Satisfied', 'Dissatisfied', 'Satisfied', 'Satisfied']
}

df = pd.DataFrame(data)

# Run the function
best_split, best_accuracy = find_best_split(df, 'service_type', 'customer_satisfaction')

print("Best Split:", best_split)
print("Best Accuracy:", round(best_accuracy, 2))