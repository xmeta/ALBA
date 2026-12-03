import copy
from dataclasses import replace
import itertools
import json
import math
import unittest
from envelope import ROOT,load_model
from spur_elbow_reference import stop
from spur_stop_reuse import StopPlan,StopReuse,number_key

def encoded(rows):
    return json.dumps(rows,separators=(',',':'),allow_nan=False)

def motion():
    return [dict(kind='stop',payload_kg=p,setting_kg=s,pose=[q,-q],ray=[i,1-i],
                 V=[v,.7],a=[3*v,2.1])
            for p,s,q,(i,v) in itertools.product((3.,5.),(0.,3.,5.),(-60.,0.,60.),((0,.1),(1,4.)))]

class SpurStopReuseTests(unittest.TestCase):
    def test_exact_reconstruction_and_scoped_reuse(self):
        m=load_model(ROOT/'config/nominal.toml')
        b=motion();plan=StopPlan.build(b)
        self.assertEqual(len(b),36);self.assertEqual(len(plan.groups),4)
        engine=StopReuse(verify=True)
        for model,N,J in (
            (m,2,.0001),
            (replace(m,arm=replace(m.arm,m1=m.arm.m1+.1)),3,.0002),
            (replace(m,arm=replace(m.arm,c1=m.arm.c1+.01,I1=m.arm.I1+.001)),5,.0003),
            (replace(m,arm=replace(m.arm,m2=m.arm.m2+.1)),2,.0001),
            (replace(m,arm=replace(m.arm,tool_mass=m.arm.tool_mass+.01)),2,.0001),
            (replace(m,arm=replace(m.arm,L1=m.arm.L1+.01)),2,.0001),
            (replace(m,arm=replace(m.arm,L2=m.arm.L2+.01)),2,.0001),
            (replace(m,arm=replace(m.arm,c2=m.arm.c2+.01)),2,.0001),
            (replace(m,arm=replace(m.arm,I2=math.nextafter(m.arm.I2,math.inf))),2,.0001),
        ):
            expected=[stop(model,x,N,J) for x in b]
            self.assertEqual(encoded(engine.evaluate(model,plan,N,J)),encoded(expected))
            self.assertEqual(encoded(StopReuse(False).evaluate(model,plan,N,J)),encoded(expected))
        s=engine.statistics()
        self.assertEqual((s['candidate_calls'],s['logical_stop_rows'],s['physical_stop_evaluations'],s['audited_rows']),(9,324,36,324))
        self.assertEqual((s['fore_cache_hits'],s['fore_cache_misses'],s['fore_cache_entries'],s['fore_kernel_evaluations']),(2,7,7,28))
        # Changing only identities reuses identical physical inputs, but
        # output labels, order, and all witness tie positions are restored.
        other=copy.deepcopy(b)
        for x in other:x['pose'][0]+=15
        self.assertEqual(encoded(engine.evaluate(m,StopPlan.build(other),2,.0001)),encoded([stop(m,x,2,.0001) for x in other]))
        self.assertEqual(engine.statistics()['fore_cache_hits'],3)
        # One changed input, or different group ordering, must be a miss.
        other[0]['V'][0]=math.nextafter(other[0]['V'][0],math.inf)
        for boxes in (other,list(reversed(b))):
            self.assertEqual(encoded(engine.evaluate(m,StopPlan.build(boxes),2,.0001)),encoded([stop(m,x,2,.0001) for x in boxes]))
        self.assertEqual(engine.statistics()['fore_cache_misses'],9)
        # Snapshot must not alias mutable input boxes.
        b[0]['pose'][0]=999
        self.assertNotEqual(engine.evaluate(m,plan,2,.0001)[0]['pose'],b[0]['pose'])

    def test_typed_keys_and_bad_input(self):
        self.assertNotEqual(number_key(0.),number_key(-0.))
        self.assertNotEqual(number_key(1),number_key(1.))
        self.assertNotEqual(number_key(1.),number_key(math.nextafter(1.,math.inf)))
        for x in (True,None,float('nan'),float('inf')):
            with self.assertRaises(ValueError):number_key(x)
        b=motion()
        for edit in ('kind','V','a','payload_kg'):
            boxes=copy.deepcopy(b)
            boxes[0][edit]={'kind':'normal','V':[1.],'a':[1.],'payload_kg':True}[edit]
            with self.assertRaises(ValueError):StopPlan.build(boxes)
        with self.assertRaises(ValueError):StopPlan.build([])
        with self.assertRaises(ValueError):StopReuse(False,True)
        # Preserve signed zero in physical grouping even if the numerical
        # output happens to coincide for this model.
        b=[copy.deepcopy(b[0]),copy.deepcopy(b[0])]
        b[0]['V'][0]=0.;b[1]['V'][0]=-0.
        self.assertEqual(len(StopPlan.build(b).groups),2)

if __name__=='__main__':unittest.main()
