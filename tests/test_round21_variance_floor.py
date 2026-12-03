from fractions import Fraction as F
import math

from pgm.algorithms.block import integrated as I
from pgm.planning.table_sizes import TableChooser, ideal_sampling_forecast, remaining_sampling


def test_population_variance_floor_and_attainment_are_independent_of_planner():
    p=[F(1,8),F(3,8),F(1,4),F(1,4)];f=[F(0),F(1),F(1,3),F(2,3)]
    mu=sum(a*b for a,b in zip(p,f));absolute=sum(a*abs(b-mu) for a,b in zip(p,f))
    for q in ([F(1,4)]*4,p,[a*abs(b-mu)/absolute for a,b in zip(p,f)]):
        residual=sum(a*a/c*(b-mu)**2 for a,b,c in zip(p,f,q))
        assert residual>=absolute**2
    assert residual==absolute**2
    # A balanced indicator under constant weights already attains the optimum.
    assert sum(F(1,2)*(v-F(1,2))**2 for v in (0,1))==F(1,4)


def make_chooser(n=14):
    return TableChooser(scopes=[(i,j) for i in range(n) for j in range(i+1,n)],cards=[2]*n,
        maximum=4096,ladder=(1024,),delta=F(1,1000),problem='variance-test',
        base_bytes=0,usable_bytes=1<<30,recovery_bytes=0,batch_bytes=0,
        compile_program=lambda scopes,cards,cap,deadline:I.mb_plan(scopes,cards,cap),
        clock=lambda:0.,deadline=100.)


def test_ideal_cost_veto_retains_current_and_does_not_veto_exact_opportunity():
    for n,should_upgrade in [(14,False),(12,True)]:
        c=make_chooser(n);first=c.first();c.ready(.01,.01,1024)
        nxt=c.consider(draws=1024,batch=1024,batch_seconds=.01,check_seconds=.001,
            forecast={'remaining_s':1.},ideal_forecast={'fresh_s':1.})
        assert (nxt is not None)==should_upgrade
        if not should_upgrade:
            assert c.current is first
            assert c.log['decisions'][-1]['action']=='ideal_sampling_does_not_repay_forecast'
            assert c.log['decisions'][-1]['ideal_sampling_forecast']['fresh_s']==1.


def test_ideal_forecast_is_fresh_and_unknown_pilot_cannot_veto():
    args=dict(absolute_deviation=.5,epsilon=.01,alpha=1e-6,batch=1024,
              batch_seconds=.01,check_seconds=.001)
    result=ideal_sampling_forecast(**args)
    assert result['variance_floor_estimate']==.25
    assert result['target_draws']==math.ceil(math.log(2e6)*(2*.25/.01**2+3/.01))
    assert result['certificate_input'] is False
    assert ideal_sampling_forecast(**dict(args,absolute_deviation=float('nan')))['fresh_s'] is None
    assert ideal_sampling_forecast(**dict(args,epsilon=1e-200))['fresh_s'] is None
    c=make_chooser();c.first();c.ready(.01,.01,1024)
    assert c.consider(draws=1024,batch=1024,batch_seconds=.01,check_seconds=.001,
        forecast={'remaining_s':1.},ideal_forecast={'fresh_s':None}) is not None


def test_same_sampling_law_has_no_fictitious_gain_from_changing_forecast_formula():
    current=remaining_sampling(draws=1024,variance=.25,mean_weight=1.,epsilon=.005,
        numerical_error=0.,alpha=1e-9,batch=1024,batch_seconds=.003,check_seconds=.001,width=.4)
    assert current['certificate_work_factor']>1
    ideal=ideal_sampling_forecast(absolute_deviation=.5,epsilon=.005,alpha=1e-9,
        batch=1024,batch_seconds=.003,check_seconds=.001,
        certificate_work_factor=current['certificate_work_factor'])
    # A fresh copy of an already optimal law cannot claim a gain just because
    # its cost formula omitted the current certificate's observed work factor.
    assert ideal['fresh_s']>=current['remaining_s']
