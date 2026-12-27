"""Native benchmark telemetry keeps distributions and wrap-safe counters."""
from collections import Counter
import unittest
from firmament.profile import FlightProfile, distribution

class Profile(unittest.TestCase):
    def test_percentiles_and_empty_samples(self):
        self.assertEqual(distribution(Counter())['samples'],0)
        self.assertIsNone(distribution(Counter())['p95'])
        r=distribution(Counter({50:95,130:4,142:1}))
        self.assertEqual((r['min'],r['p50'],r['p95'],r['p99'],r['max']),(50,50,50,130,142))
        self.assertEqual(sum(r['histogram'].values()),r['samples'])
    def test_native_counter_wrap(self):
        p=FlightProfile();s=bytearray(32)
        for late,loop in ((254,1),(255,2),(0,2),(0,1)):
            s[22:26]=bytes((120,149,loop,late));p.observe(s,9)
        r=p.report()
        self.assertEqual(r['late_loops'],2)
        self.assertEqual(r['loop_frames']['histogram'],{'1':2,'2':2})
        self.assertEqual(r['objects_per_line']['max'],9)
    def test_native_route_reports(self):
        from firmament import routes,build
        from firmament.replay import play
        s=routes.generate();s['routes']=s['routes'][:1]
        s['routes'][0]['gates']=s['routes'][0]['gates'][:3]
        s['routes'][0]['need']=3
        row=play(build.cartridge(s),s)[0]
        p=row['profile'];samples=p['draw_finish_ly']['samples']
        self.assertGreater(samples,100)
        self.assertLessEqual(samples,row['flight_frames'])
        self.assertEqual(p['loop_frames']['max'],1)
        self.assertEqual(p['late_loops'],0)
        self.assertLess(p['draw_finish_ly']['max'],144)
        self.assertGreaterEqual(p['present_finish_ly']['min'],144)
        for key in ('draw_finish_ly','present_finish_ly','loop_frames','objects_per_line'):
            self.assertEqual(sum(p[key]['histogram'].values()),samples)

if __name__=='__main__':unittest.main()
