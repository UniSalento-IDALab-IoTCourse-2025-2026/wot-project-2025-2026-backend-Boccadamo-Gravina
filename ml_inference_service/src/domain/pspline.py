import numpy as np
from scipy.optimize import lsq_linear
from sklearn.preprocessing import SplineTransformer


class PSpline:
    """Spline penalizzata (P-spline): minimi quadrati penalizzati, con monotonia opzionale."""

    def __init__(self, n_basis: int = 12, lam: float = 1.0, monotone: bool = False):
        self.n_basis, self.lam, self.monotone = n_basis, lam, monotone

    def fit(self, X: np.ndarray, y: np.ndarray) -> "PSpline":
        x = X[:, 0]
        knots = np.unique(np.quantile(x, np.linspace(0, 1, self.n_basis - 2)))
        self.st_ = SplineTransformer(
            degree=3,
            knots=knots.reshape(-1, 1),
            extrapolation="constant",
            include_bias=True,
        ).fit(X)
        B = self.st_.transform(X)
        K = B.shape[1]
        D2 = np.diff(np.eye(K), n=2, axis=0)
        sqrt_lam = np.sqrt(self.lam)

        if not self.monotone:
            A = B.T @ B + self.lam * (D2.T @ D2) + 1e-10 * np.eye(K)
            self.theta_ = np.linalg.solve(A, B.T @ y)
        else:
            T = np.tril(np.ones((K, K)))
            A = np.vstack([B @ T, sqrt_lam * (D2 @ T)])
            b = np.concatenate([y, np.zeros(D2.shape[0])])
            lower = np.r_[-np.inf, np.zeros(K - 1)]
            sol = lsq_linear(A, b, bounds=(lower, np.full(K, np.inf)), method="bvls")
            self.theta_ = T @ sol.x
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.st_.transform(X) @ self.theta_