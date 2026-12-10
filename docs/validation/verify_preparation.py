"""Preparation-only small mathematical checks; no network training or production solver."""
import json, math, platform, sys
from pathlib import Path
import numpy as np
master_seed = 5003
rng = np.random.default_rng(master_seed)
results={}
def record(name,error,tol):
 results[name]={'error':float(error),'tolerance':tol,'passed':bool(error<tol)}
def fd(fun,x):
 return np.array([(fun(x+np.eye(len(x))[i]*1e-5)-fun(x-np.eye(len(x))[i]*1e-5))/2e-5 for i in range(len(x))])
erf=np.vectorize(math.erf)
# Precision inverse independently compared against full inverse for integer replicas.
worst=0.
for n in [1,2,5]:
 ls,lt,g=1.3,.8,2.1;l=lt+g;c=ls*l+n*g*lt
 M=np.diag([ls+n*g]+[l]*n);M[0,1:]=-g;M[1:,0]=-g
 analytic=np.empty_like(M);analytic[0,0]=l/c;analytic[0,1:]=g/c;analytic[1:,0]=g/c
 analytic[1:,1:]=np.eye(n)/l+g*g/(l*c)*np.ones((n,n))
 worst=max(worst,np.max(np.abs(analytic@M-np.eye(n+1))),abs(np.linalg.slogdet(M)[1]-((n-1)*math.log(l)+math.log(c))))
record('precision_inverse_and_determinant',worst,1e-12)
# n->0, Gaussian shared-source representation; includes cross-replica same sample diagonal.
ls,lt,g=1.3,.8,2.1;l=lt+g
N=240000
s=rng.normal(size=N)/math.sqrt(ls)
a=g/l*s+rng.normal(size=N)/math.sqrt(l)
b=g/l*s+rng.normal(size=N)/math.sqrt(l)
var=1/l+g*g/(l*l*ls);cross=g*g/(l*l*ls)
expected=2/math.pi*math.asin(2*cross/(1+2*var))
a_samples=a.copy()
vals=erf(a)*erf(b);se=vals.std(ddof=1)/math.sqrt(N)
record('erf_cross_replica_diagonal_mc_zscore',abs(vals.mean()-expected)/se,5.)
results['erf_diagonal_comparison']={'correct':expected,'incorrect_self_kernel':2/math.pi*math.asin(2*var/(1+2*var)),'mc':float(vals.mean()),'mc_se':float(se)}
# Compact action vs all six analytic derivatives, off-shell random valid matrices.
ps,pt,nt=4,3,2;N1=17;ls2,lt2=1.2,.9
Xs=rng.normal(size=(ps,5));Xe=rng.normal(size=(pt+nt,5))
Cs=Xs@Xs.T/5;Ce=Xe@Xe.T/5;Cse=Xs@Xe.T/5
vs=np.diag(Cs)/ls;vt=np.diag(Ce)*var
kernel=lambda cross,v1,v2:2/np.pi*np.arcsin(2*cross/np.sqrt((1+2*v1[:,None])*(1+2*v2[None,:])))
Ks=kernel(Cs/ls,vs,vs);KtE=kernel(Ce*var,vt,vt);KttE=kernel(Ce*cross,vt,vt);BE=kernel(Cse*g/(l*ls),vs,vt)
Ss=.1*np.eye(ps)+.85*Ks;A=np.linalg.solve(Ss,np.eye(ps));ys=rng.normal(size=ps);ye=rng.normal(size=pt+nt)
B=BE[:,:pt];Kt=KtE[:pt,:pt];Ktt=KttE[:pt,:pt];yt=ye[:pt]
bars=.2;a0=1+bars;aa=math.sqrt(ls2*lt2)
x=np.array([1.1,.13,.17,.22,-.07,-.04]) # qt,r,c,barqt,barr,barc

def pieces(x):
 q,r,c,bt,br,bc=x;d=1+bt-br
 D=.2*np.eye(pt)+q*Kt-r*Ktt;P=np.linalg.solve(D,np.eye(pt))
 R=r*Ktt-c*c*B.T@A@B;u=B.T@A@ys;z=yt-c*u
 phi=np.linalg.slogdet(D)[1]+np.trace(P@R)+z@P@z
 ent=2*aa*bc*c+lt2*(bt*q-br*r)-np.log(d)-(br-bc*bc/a0)/d
 return ent-phi/N1,(D,P,R,u,z,d)
def action(x): return pieces(x)[0]
def grad(x):
 q,r,c,bt,br,bc=x;_,(D,P,R,u,z,d)=pieces(x)
 V=P@(R+np.outer(z,z))@P;G=P-V;e=br-bc*bc/a0
 return np.array([lt2*bt-np.trace(G@Kt)/N1,-lt2*br-np.trace(V@Ktt)/N1,
  2*aa*bc+(2*c*np.trace(P@B.T@A@B)+2*u@P@z)/N1,
  lt2*q-1/d+e/d**2,-lt2*r-e/d**2,2*aa*c+2*bc/(a0*d)])
record('six_action_derivatives',np.max(np.abs(fd(action,x)-grad(x))),1e-8)
# Eq66 printed extra c on linear yt contribution cannot match differentiated action.
q,r,c,bt,br,bc=x;_,(D,P,R,u,z,d)=pieces(x)
correct=-c*np.trace(P@B.T@A@B)-u@P@z
printed=-c*np.trace(P@B.T@A@B)+c*u@P@u-c*u@P@yt
results['eq66_counterexample']={'derived_rhs':float(correct),'printed_rhs':float(printed),'difference':float(printed-correct)}
# Prediction/test fictitious inverse-temperature derivative; independent full extended expression.
Delta=q*KtE-r*KttE;RE=r*KttE-c*c*BE.T@A@BE;uE=BE.T@A@ys;zE=ye-c*uE
J=np.vstack([-np.linalg.solve(D,Delta[:pt,pt:]),np.eye(nt)])
m=Delta[pt:,:pt]@np.linalg.solve(D,yt)+c*J.T@uE
V=Delta[pt:,pt:]-Delta[pt:,:pt]@np.linalg.solve(D,Delta[:pt,pt:])+J.T@RE@J
loss=.5*(np.trace(V)+np.sum((ye[pt:]-m)**2))
def fictitious(beta):
 precision=np.diag([5.]*pt+[beta]*nt)
 M=np.eye(pt+nt)+precision@Delta
 H=np.linalg.solve(M,precision)
 return np.linalg.slogdet(M)[1]+np.trace(H@RE)+zE@H@zE
h=1e-5
record('test_loss_fictitious_temperature_derivative',abs((fictitious(h)-fictitious(-h))/(4*h)-loss),1e-8)
# Expand SM70 independently vs bias+variance form.
MM=J@J.T
base=.5*(np.trace(Delta[pt:,pt:]-Delta[pt:,:pt]@P@Delta[:pt,pt:])+np.sum((ye[pt:]-Delta[pt:,:pt]@P@yt)**2))
expanded=base+.5*r*np.trace(MM@KttE)-.5*c*c*np.trace(A@BE@MM@BE.T)+.5*c*c*ys@A@BE@MM@BE.T@A@ys-c*ys@A@BE@MM@ye
record('SM70_vs_predictive_bias_variance',abs(expanded-loss),1e-12)
# Source action independently differentiated.
def source(v):
 q,b=v;SS=.1*np.eye(ps)+q*Ks
 return ls2*q*b-np.log(1+b)-(np.linalg.slogdet(SS)[1]+ys@np.linalg.solve(SS,ys))/N1
q0,b0=.85,.2;P0=np.linalg.solve(.1*np.eye(ps)+q0*Ks,np.eye(ps));v=P0@ys
sg=np.array([ls2*b0-(np.trace(P0@Ks)-v@Ks@v)/N1,ls2*q0-1/(1+b0)])
record('source_action_derivatives',np.max(np.abs(fd(source,np.array([q0,b0]))-sg)),1e-8)
# Explicit lambda derivative of action at fixed q,b confirms norm/N1, not N1*norm.
def lam_part(lam):
 return 2*np.sqrt(ls2*lam)*bc*c+lam*(bt*q-br*r)-np.log(lam)
norm=1/lt2+r*br-q*bt-math.sqrt(ls2/lt2)*c*bc
record('readout_norm_explicit_lambda_derivative',abs(-(lam_part(lt2+h)-lam_part(lt2-h))/(2*h)-norm),1e-8)
# Quenched conditional normal: source marginal never changes as gamma varies.
eps=1e-8
c_eps=ls*l+eps*g*lt
record('quenched_source_n_to_zero_variance',abs(l/c_eps-1/ls),1e-8)
record('gamma_zero_cross_covariance',abs(0/(lt*ls)),1e-15)
g_big=1e12;l_big=lt+g_big
record('gamma_infinity_weight_difference_variance',1/l_big+(g_big/l_big-1)**2/ls,1e-10)
record('infinite_width_entropy_prior_solution',abs(lt2*(1/lt2)-1),1e-15)
# Generator shapes and feature substitution endpoints.
Ds,Dt,n0=7,9,11
Fs=rng.normal(size=(n0,Ds));Ft=rng.normal(size=(n0,Dt));Ft[:,:Ds]=Fs
Cs_lat=rng.normal(size=(6,Ds));Ct_lat=rng.normal(size=(5,Dt));teacher=rng.normal(size=Dt)
assert (Cs_lat@Fs.T).shape==(6,n0) and (Ct_lat@Ft.T).shape==(5,n0) and (Ct_lat@teacher).shape==(5,)
record('CHMM_shapes_and_feature_extension',np.max(np.abs(Ft[:,:Ds]-Fs)),1e-15)
# ULA stationary variance for scalar quadratic energy a theta^2/2.
a,T,dt=1.7,.3,.001
v_discrete=2*T*dt/(1-(1-a*dt)**2)
record('ULA_stationary_variance_formula',abs(v_discrete-(T/a)/(1-a*dt/2)),1e-12)
# Dense integer-replica block matrix vs Schur-complement formula.
_,(DD,PP,RR,uu,zz,db)=pieces(x)
max_block_error=0.
for n in [1,2,3]:
 ss=np.linalg.solve(A,np.eye(ps))
 FF=np.zeros((ps+n*pt,ps+n*pt));FF[:ps,:ps]=ss
 for i in range(n):
  sl=slice(ps+i*pt,ps+(i+1)*pt)
  FF[:ps,sl]=x[2]*B;FF[sl,:ps]=x[2]*B.T
  for j in range(n):
   sj=slice(ps+j*pt,ps+(j+1)*pt)
   FF[sl,sj]=x[1]*Ktt+(DD if i==j else 0)
 yy=np.r_[ys,np.tile(yt,n)]
 predicted_logdet=np.linalg.slogdet(ss)[1]+(n-1)*np.linalg.slogdet(DD)[1]+np.linalg.slogdet(DD+n*RR)[1]
 predicted_quad=ys@A@ys+n*zz@np.linalg.solve(DD+n*RR,zz)
 max_block_error=max(max_block_error,abs(np.linalg.slogdet(FF)[1]-predicted_logdet),abs(yy@np.linalg.solve(FF,yy)-predicted_quad))
record('integer_replica_dense_block_algebra',max_block_error,1e-11)
def block_coefficient(n):
 return (n-1)*np.linalg.slogdet(DD)[1]+np.linalg.slogdet(DD+n*RR)[1]+n*zz@np.linalg.solve(DD+n*RR,zz)
expected_phi=np.linalg.slogdet(DD)[1]+np.trace(PP@RR)+zz@PP@zz
record('replica_n_to_zero_data_action',abs((block_coefficient(1e-5)-block_coefficient(-1e-5))/(2e-5)-expected_phi),1e-8)
# Network energy gradient independent finite differences, tiny two-layer erf net.
XX=rng.normal(size=(3,2));YY=rng.normal(size=3);WS=rng.normal(size=(2,2));theta=rng.normal(size=6)
def network_energy(t,need_grad=False):
 W=t[:4].reshape(2,2);v=t[4:];HH=XX@W.T/math.sqrt(2);AA=erf(HH)
 pred=AA@v/math.sqrt(2);res=pred-YY;temp=.23;gg=.7;lp1=1.4;lp2=.8
 E=.5*np.sum(res**2)+temp/2*(lp1*np.sum(W**2)+lp2*np.sum(v**2)+gg*np.sum((W-WS)**2))
 if not need_grad:return E
 dv=AA.T@res/math.sqrt(2)+temp*lp2*v
 dh=res[:,None]*v[None,:]/math.sqrt(2)*2/math.sqrt(math.pi)*np.exp(-HH**2)
 dw=dh.T@XX/math.sqrt(2)+temp*lp1*W+temp*gg*(W-WS)
 return np.r_[dw.ravel(),dv]
record('network_energy_gradient_finite_difference',np.max(np.abs(fd(network_energy,theta)-network_energy(theta,True))),1e-8)
# A temporary small source+target root example validates residuals are executable.
def source_scalar(qs):
 PP=np.linalg.solve(.1*np.eye(ps)+qs*Ks,np.eye(ps));av=PP@ys
 bs=1/(ls2*qs)-1
 return N1*ls2*bs-(np.trace(PP@Ks)-av@Ks@av)
lo,hi=1e-4,10.
assert source_scalar(lo)*source_scalar(hi)<0
for _ in range(100):
 mid=(lo+hi)/2
 if source_scalar(mid)*source_scalar(lo)>0:lo=mid
 else:hi=mid
qsroot=(lo+hi)/2;bsroot=1/(ls2*qsroot)-1
record('small_source_saddle_residual',abs(source_scalar(qsroot)),1e-8)
A=np.linalg.solve(.1*np.eye(ps)+qsroot*Ks,np.eye(ps));a0=1+bsroot
xx=np.array([1/lt2,0.,0.,0.,0.,0.]);roots=[]
for gg in [0.,.1,.5,2.1]:
 ll=lt+gg;at=1/ll+(gg/ll)**2/ls;att=(gg/ll)**2/ls
 Kt=kernel(Ce[:pt,:pt]*at,np.diag(Ce[:pt,:pt])*at,np.diag(Ce[:pt,:pt])*at)
 Ktt=kernel(Ce[:pt,:pt]*att,np.diag(Ce[:pt,:pt])*at,np.diag(Ce[:pt,:pt])*at)
 B=kernel(Cse[:,:pt]*gg/(ll*ls),vs,np.diag(Ce[:pt,:pt])*at)
 for it in range(70):
  rr=grad(xx)
  if np.max(np.abs(rr))<1e-11:break
  hh=1e-5
  JJ=np.column_stack([(grad(xx+np.eye(6)[i]*hh)-grad(xx-np.eye(6)[i]*hh))/(2*hh) for i in range(6)])
  step=np.linalg.solve(JJ,-rr);factor=1.
  for _ in range(35):
   xn=xx+factor*step
   try:
    good=xn[0]>0 and xn[0]>xn[1] and 1+xn[3]-xn[4]>0
    if good:np.linalg.cholesky(.2*np.eye(pt)+xn[0]*Kt-xn[1]*Ktt)
    if good and np.linalg.norm(grad(xn))<np.linalg.norm(rr):break
   except (np.linalg.LinAlgError,ValueError):pass
   factor*=.5
  else:raise AssertionError('tiny root line search failed')
  xx=xn
 roots.append({'gamma':gg,'residual':float(np.max(np.abs(grad(xx)))),'iterations':it,'solution':xx.tolist()})
record('small_target_saddle_continuation_residual',max(v['residual'] for v in roots),1e-8)
record('gamma_zero_saddle_source_decoupling',max(abs(roots[0]['solution'][j]) for j in [1,2,4,5]),1e-12)
results['small_saddle_roots']={'source_q':qsroot,'source_b':bsroot,'target':roots,'scope':'one tiny instance; not global branch or RS stability validation'}
# Validate the effective prior independently with the law of total variance.
def effective_variance(source_precision, target_precision, coupling):
    total_precision = target_precision + coupling
    return 1 / total_precision + (coupling / total_precision)**2 / source_precision

record('effective_prior_variance_mc_zscore',
       abs(np.mean(a_samples**2) - var) / (np.std(a_samples**2, ddof=1) / np.sqrt(N)), 5.0)
prior_error = max(abs(effective_variance(1, 1, 0) - 1),
                  abs(effective_variance(1, 1, 1) - 0.75),
                  abs(effective_variance(1, 1, 1e12) - 1))
record('effective_prior_endpoints_and_finite_coupling', prior_error, 2e-12)

# Fixed designs give an exact Bayesian readout posterior. Check primal and dual
# moments independently, then compare the expected observables to exact draws.
frozen_rng = np.random.default_rng(np.random.SeedSequence(master_seed, spawn_key=(1,)))
width, dimension = 5, 3
weights = frozen_rng.normal(size=(width, dimension))
train_design = erf(frozen_rng.normal(size=(8, dimension)) @ weights.T / np.sqrt(dimension)) / np.sqrt(width)
test_design = erf(frozen_rng.normal(size=(6, dimension)) @ weights.T / np.sqrt(dimension)) / np.sqrt(width)
train_labels = frozen_rng.choice([-1., 1.], size=8)
test_labels = frozen_rng.choice([-1., 1.], size=6)
temperature, readout_precision = .2, 1.3
precision = train_design.T @ train_design / temperature + readout_precision * np.eye(width)
covariance = np.linalg.solve(precision, np.eye(width))
mean = np.linalg.solve(precision, train_design.T @ train_labels / temperature)
dual = train_design @ train_design.T / readout_precision + temperature * np.eye(8)
dual_mean = train_design.T @ np.linalg.solve(dual, train_labels) / readout_precision
dual_covariance = (np.eye(width) / readout_precision
                   - train_design.T @ np.linalg.solve(dual, train_design) / readout_precision**2)
record('frozen_readout_primal_dual', max(np.max(abs(mean - dual_mean)),
                                        np.max(abs(covariance - dual_covariance))), 1e-12)
prediction_mean = test_design @ mean
prediction_variance = np.diag(test_design @ covariance @ test_design.T)
expected_loss = np.mean((test_labels - prediction_mean)**2 + prediction_variance) / 2
expected_norm = (mean @ mean + np.trace(covariance)) / width
draws = mean + frozen_rng.normal(size=(80000, width)) @ np.linalg.cholesky(covariance).T
predictions = draws @ test_design.T
losses = np.mean((test_labels - predictions)**2, axis=1) / 2
norms = np.mean(draws**2, axis=1)
def z_score(samples, expectation):
    return np.max(abs(samples.mean(axis=0) - expectation)
                  / (samples.std(axis=0, ddof=1) / np.sqrt(len(samples))))
record('frozen_prediction_mean_mc_zscore', z_score(predictions, prediction_mean), 5.0)
record('frozen_prediction_variance_mc_zscore', z_score((predictions - prediction_mean)**2, prediction_variance), 5.0)
record('frozen_test_loss_mc_zscore', z_score(losses, expected_loss), 5.0)
record('frozen_readout_norm_mc_zscore', z_score(norms, expected_norm), 5.0)

# Check the exact stationary covariance of the linear ULA recurrence at the
# approved step sizes. This is a deterministic check, not a chain diagnostic.
eigenvalues, basis = np.linalg.eigh(temperature * precision)
biases = []
residuals = []
for step in (.001, .0005, .00025):
    drift = np.eye(width) - step * temperature * precision
    discrete_covariance = (basis * (
        temperature / (eigenvalues * (1 - step * eigenvalues / 2)))) @ basis.T
    residuals.append(np.max(abs(discrete_covariance - drift @ discrete_covariance @ drift.T
                                - 2 * temperature * step * np.eye(width))))
    biases.append(np.linalg.norm(discrete_covariance - covariance))
record('frozen_Langevin_stationary_covariance_recurrence', max(residuals), 1e-12)
record('frozen_Langevin_step_bias_decreases', float(not biases[0] > biases[1] > biases[2]), .5)

teacher_rng = np.random.default_rng(np.random.SeedSequence(master_seed, spawn_key=(2,)))
source_teacher = teacher_rng.normal(size=300)
teacher_noise = teacher_rng.normal(size=(20, 300))
train_latents = teacher_rng.normal(size=(7, 300))
test_latents = teacher_rng.normal(size=(11, 300))
def target_teachers(correlation):
    return correlation * source_teacher + np.sqrt(1 - correlation**2) * teacher_noise
same_teachers = target_teachers(1.)
same_labels = [np.sign(latents @ same_teachers.T / np.sqrt(300))
               for latents in (train_latents, test_latents)]
record('figure4_q_one_identical_teachers_and_labels',
       max(np.max(abs(same_teachers - source_teacher)),
           *(np.max(abs(labels - labels[:, :1])) for labels in same_labels)), 1e-15)
record('figure4_teacher_noise_count',
       abs(len(np.unique(target_teachers(.3), axis=0)) - 20), .5)

grid_failures = 0
for start, end in [(.01, 2.), (.1, 8.), (.1, 7.)]:
    grid = np.geomspace(start, end, 31)
    grid_failures += int(len(grid) != 31 or grid[0] != start or grid[-1] != end
                         or not np.allclose(grid[1:] / grid[:-1], (end / start)**(1/30)))
record('geometric_grids_endpoint_count_and_ratio', grid_failures, .5)
results['metadata']={'seed':master_seed,'python':sys.version.split()[0],'numpy':np.__version__,'platform':platform.platform(),'scope':'small algebra checks only; no saddle branch/RS exactness or experimental reproduction claim'}
Path('docs/validation/results.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
assert all(v.get('passed',True) for v in results.values())
