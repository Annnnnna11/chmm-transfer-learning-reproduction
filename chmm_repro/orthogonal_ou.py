"""Optional OU factorization for full-batch Langevin experiments."""
import numpy as np

from .model import GibbsEnergy, Weights


class OrthogonalOU:
    def __init__(self, model, dt):
        if model.frozen:
            raise ValueError("fixed-feature models already have an exact readout posterior")
        _, singular, vh = np.linalg.svd(model.x, full_matrices=True)
        threshold = max(model.x.shape)*np.finfo(np.float64).eps*singular[0]
        rank = np.count_nonzero(singular > threshold)
        if rank == 0:
            raise ValueError("empty training input span")
        self.q, self.u = (np.ascontiguousarray(vh[s].T) for s in (slice(None, rank), slice(rank, None)))
        # Preserve the original N0 denominator inside the reused evaluator.
        scale = np.sqrt(rank/model.x.shape[1])
        source = None if model.source is None else model.source@self.q
        self.reduced = GibbsEnergy((model.x@self.q)*scale, model.y, model.prior, model.coupling, source)
        self.precision = model.prior.hidden+model.coupling
        self.center = 0. if model.source is None else (model.coupling/self.precision)*(model.source@self.u)
        rate = model.prior.temperature*self.precision*dt
        self.decay = np.exp(-rate)
        self.innovation = np.sqrt(-np.expm1(-2*rate)/self.precision)
        self.stationary_scale = 1/np.sqrt(self.precision)

    def split(self, weights):
        return Weights(weights.hidden@self.q, weights.readout.copy()), weights.hidden@self.u

    def reconstruct(self, active, orthogonal):
        return Weights(active.hidden@self.q.T+orthogonal@self.u.T, active.readout)

    def evolve(self, orthogonal, generator):
        orthogonal *= self.decay
        orthogonal += (1-self.decay)*self.center + self.innovation*generator.standard_normal(orthogonal.shape)

    def refresh(self, shape, generator):
        return self.center + self.stationary_scale*generator.standard_normal(shape)
