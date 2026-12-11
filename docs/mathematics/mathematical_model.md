# Mathematical model

CHMM draws Gaussian latent vectors, feature matrices and a teacher. ReLU applied to the scaled latent projection generates the inputs. Teacher sign projections generate the labels. Column or row replacement changes the target feature matrix, with all paired latent vectors and labels held fixed. [Data specification](dataset_specification.md)

The student is a one-hidden-layer erf network with Gaussian hidden and readout priors. The source and target Gibbs problems share a temperature convention. A finite coupling penalizes departure from fixed source hidden weights, and the independent freeze branch conditions on those weights. The frozen readout has a Gaussian posterior and an exact conditional benchmark (F27). [Formula registry](formula_registry.md) · [Corrections and derivations](formula_corrections.md)

The Langevin implementation uses Euler–Maruyama. Independent source chains, fixed-source target diagnostics, effective sample sizes and step-size checks govern simulation acceptance. The separate replica-symmetric solver tracks saddle branches using continuation and multiple initializations. Test half-MSE combines squared prediction-mean error and predictive variance, which is split into connected and source/cross-replica terms. [Formula-to-algorithm mapping](formula_to_algorithm.md) · [Acceptance criteria](acceptance_criteria.md)
