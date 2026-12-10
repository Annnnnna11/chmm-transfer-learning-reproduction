"""One-hidden-layer erf model, Gibbs energy and exact frozen readout (F01–F06, F27)."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import erf

from .config import Prior


@dataclass
class Weights:
    hidden: np.ndarray
    readout: np.ndarray

    @classmethod
    def initialize(cls, width, dimension, prior, generator, fixed=None):
        hidden = (generator.normal(size=(width, dimension)) / np.sqrt(prior.hidden)
                  if fixed is None else np.array(fixed, dtype=np.float64, copy=True))
        if hidden.shape != (width, dimension):
            raise ValueError("fixed source must have the same input dimension and hidden width")
        return cls(hidden, generator.normal(size=width) / np.sqrt(prior.readout))


def features(inputs, hidden):
    return erf(inputs @ hidden.T / np.sqrt(inputs.shape[1])) / np.sqrt(hidden.shape[0])


def predict(inputs, weights):
    return features(inputs, weights.hidden) @ weights.readout


@dataclass
class GibbsEnergy:
    x: np.ndarray
    y: np.ndarray
    prior: Prior
    coupling: float = 0.
    source: np.ndarray | None = None
    frozen: bool = False

    def __post_init__(self):
        if self.x.ndim != 2 or self.y.shape != (len(self.x),):
            raise ValueError("training arrays must have shape P×d and P")
        if not np.isfinite(self.coupling) or self.coupling < 0:
            raise ValueError("use finite nonnegative coupling or the separate frozen branch")
        if (self.coupling > 0 or self.frozen) and self.source is None:
            raise ValueError("coupled and frozen models require a fixed source")
        if self.frozen and self.coupling != 0:
            raise ValueError("the frozen branch has no finite coupling field")
        if self.source is not None:
            self.source = np.array(self.source, dtype=np.float64, copy=True)
            self.source.setflags(write=False)
        self._input_scale = 1 / np.sqrt(self.x.shape[1])
        self._design = features(self.x, self.source) if self.frozen else None
        if self.frozen:
            self._readout_hessian = (self._design.T @ self._design
                                     + self.prior.temperature * self.prior.readout * np.eye(self.source.shape[0]))
            self._readout_forcing = self._design.T @ self.y

    def data_loss_gradient(self, weights):
        """Half-sum loss and its independent first- and second-layer gradients."""
        width_scale = 1 / np.sqrt(weights.readout.size)
        preactivation = (self.x @ weights.hidden.T) * self._input_scale
        activation = erf(preactivation)
        residual = (activation @ weights.readout) * width_scale - self.y
        grad_readout = (activation.T @ residual) * width_scale
        delta = (2 * width_scale / np.sqrt(np.pi)) * np.exp(-preactivation**2)
        delta *= residual[:, None] * weights.readout[None, :]
        grad_hidden = (delta.T @ self.x) * self._input_scale
        return float(.5 * (residual @ residual)), grad_hidden, grad_readout

    def gradient(self, weights):
        if self.frozen:
            return None, self._readout_hessian @ weights.readout - self._readout_forcing
        _, grad_hidden, grad_readout = self.data_loss_gradient(weights)
        temperature = self.prior.temperature
        grad_hidden += temperature * self.prior.hidden * weights.hidden
        grad_readout += temperature * self.prior.readout * weights.readout
        if self.coupling:
            grad_hidden += temperature * self.coupling * (weights.hidden - self.source)
        return grad_hidden, grad_readout

    def observables(self, weights, test_x=None, test_y=None):
        prediction = (self._design @ weights.readout if self.frozen else predict(self.x, weights))
        residual = prediction - self.y
        train_loss = float(.5 * (residual @ residual))
        hidden_norm = float(np.vdot(weights.hidden, weights.hidden))
        readout_norm = float(weights.readout @ weights.readout)
        distance = np.nan if self.source is None else float(np.sum((weights.hidden - self.source)**2))
        penalty = self.prior.hidden * hidden_norm + self.prior.readout * readout_norm
        if self.coupling:
            penalty += self.coupling * distance
        output = {
            "train_loss": train_loss,
            "energy": float(train_loss + self.prior.temperature * penalty / 2),
            "hidden_sq_norm": hidden_norm,
            "readout_sq_norm": readout_norm,
            "readout_mean_sq": readout_norm / weights.readout.size,
            "readout_scaled_sq": self.prior.readout * readout_norm / weights.readout.size,
            "source_distance_sq": distance,
        }
        if test_x is not None:
            output["test_loss"] = float(np.mean((predict(test_x, weights) - test_y)**2) / 2)
        return output


def frozen_posterior(x, y, fixed_hidden, prior):
    """Exact readout mean and covariance obtained by completing the square."""
    design = features(x, fixed_hidden)
    precision = design.T @ design / prior.temperature + prior.readout * np.eye(design.shape[1])
    factor = cho_factor(precision, lower=True)
    mean = cho_solve(factor, design.T @ y / prior.temperature)
    covariance = cho_solve(factor, np.eye(len(mean)))
    return mean, covariance


def frozen_observables(x, y, fixed_hidden, mean, covariance):
    design = features(x, fixed_hidden)
    prediction = design @ mean
    variance = np.einsum("ij,ij->i", design @ covariance, design)
    return {"prediction_mean": prediction, "prediction_variance": variance,
            "test_loss": float(np.mean((prediction-y)**2 + variance) / 2),
            "readout_mean_sq": float((mean @ mean + np.trace(covariance)) / len(mean))}
