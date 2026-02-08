def calculate_split_accuracies(y_true_left, y_pred_left, y_true_right, y_pred_right):
    """
    Calculate the accuracy of the left and right splits in a binary classification model.

    Parameters:
    - y_true_left: List of true labels for the left split.
    - y_pred_left: List of predicted labels for the left split.
    - y_true_right: List of true labels for the right split.
    - y_pred_right: List of predicted labels for the right split.

    Returns:
    - accuracy_left: Accuracy of the left split.
    - accuracy_right: Accuracy of the right split.
    - overall_accuracy: Overall accuracy of the split.
    """
    # Calculate accuracy for each split
    accuracy_left = sum(1 for true, pred in zip(y_true_left, y_pred_left) if true == pred) / len(y_true_left)
    accuracy_right = sum(1 for true, pred in zip(y_true_right, y_pred_right) if true == pred) / len(y_true_right)

    # Calculate the overall accuracy of the split
    total_left = len(y_true_left)
    total_right = len(y_true_right)
    total_predictions = total_left + total_right

    overall_accuracy = (accuracy_left * total_left + accuracy_right * total_right) / total_predictions

    return accuracy_left, accuracy_right, overall_accuracy

# Example usage:
# True labels and predicted labels for the left split
y_true_left = [1, 0, 1, 1]
y_pred_left = [1, 0, 1, 1]

# True labels and predicted labels for the right split
y_true_right = [0, 0, 1, 0]
y_pred_right = [0, 0, 0, 0]

accuracy_left, accuracy_right, overall_accuracy = calculate_split_accuracies(y_true_left, y_pred_left, y_true_right, y_pred_right)

print(f"Accuracy of Left Split: {accuracy_left:.2f}")
print(f"Accuracy of Right Split: {accuracy_right:.2f}")
print(f"Overall Accuracy of the Split: {overall_accuracy:.2f}")