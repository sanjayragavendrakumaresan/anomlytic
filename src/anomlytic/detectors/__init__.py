"""Online anomaly detection algorithms."""
from anomlytic.detectors.multivariate import MultivariateDetector
from anomlytic.detectors.robust import RollingRobustDetector

__all__ = ["MultivariateDetector", "RollingRobustDetector"]
