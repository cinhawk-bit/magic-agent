from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.metrics import accuracy_score, f1_score, classification_report
from sklearn.preprocessing import StandardScaler
from sklearn.datasets import make_classification, make_regression
from sklearn.model_selection import KFold, cross_val_score
from sklearn.preprocessing import PolynomialFeatures
import pandas as pd
import numpy as np

def logistic_regression_hyperparameter_tuning(test_size=0.2, random_state=42):
    """
    Perform hyperparameter tuning on a Logistic Regression classifier using GridSearchCV,
    and return the best accuracy score.

    Args:
        test_size (float): Proportion of test data (default is 0.2).
        random_state (int): Random state for reproducibility (default is 42).

    Returns:
        float: Best accuracy score after hyperparameter tuning.
    """
    # 1. Generate synthetic classification data
    X, y = make_classification(n_samples=1000, n_features=20, n_informative=15,
                               n_redundant=5, random_state=random_state, class_sep=0.7)

    # 2. Split the data into training and validation sets
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=test_size, random_state=random_state)

    # 3. Optionally scale the features
    scaler = StandardScaler()
    X_train = scaler.fit_transform(X_train)
    X_val = scaler.transform(X_val)

    # 4. Define the Logistic Regression model
    model = LogisticRegression(solver='liblinear', random_state=random_state)

    # 5. Set up hyperparameter grid for tuning
    param_grid = {
        'penalty': ['l1', 'l2'],           # L1 (Lasso) or L2 (Ridge) regularization
        'C': [0.01, 0.1, 1, 10, 100],      # Regularization strength
        'max_iter': [100, 200, 300]        # Number of iterations
    }

    # 6. Perform hyperparameter tuning using GridSearchCV, put cv=5, and scoring='accuracy'
    grid_search = GridSearchCV(model, param_grid, cv=5, scoring='accuracy')
    grid_search.fit(X_train, y_train)

    # 7. Get the best model and make predictions
    best_model = grid_search.best_estimator_
    y_val_pred = best_model.predict(X_val)

    # 8. Calculate accuracy on the validation set
    accuracy = accuracy_score(y_val, y_val_pred)

    print(f"Best Hyperparameters: {grid_search.best_params_}")
    return accuracy

# Example usage
best_accuracy = logistic_regression_hyperparameter_tuning()
print(f"Best validation accuracy: {best_accuracy:.2f}")