from datetime import date
import hashlib
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from gtfs_line import freeze
from traffic_counts import add_count_traffic, read_counts

COUNTS = 'station,direction,start,end,count,unit,source\n'


class StudyInputsTests(unittest.TestCase):
    def test_count_topup_keeps_the_prepared_actors_and_audits_the_window(self):
        network = (b'<net><edge id="app"><lane id="app_0" index="0" speed="10" length="100"/></edge>'
                   b'<edge id="exit"><lane id="exit_0" index="0" speed="10" length="100"/></edge>'
                   b'<connection from="app" to="exit" fromLane="0" toLane="0"/></net>')
        routes = (b'<routes><vType id="car" vClass="passenger"/>'
                  b'<vehicle id="existing" type="car" depart="28800"><route edges="app exit"/></vehicle></routes>')
        mapping = {
            'network_sha256': hashlib.sha256(network).hexdigest(),
            'stations': {'site': {'in': {'edge': 'app', 'lane': 'app_0', 'position_metres': 40, 'top_up': True}}},
        }
        with tempfile.TemporaryDirectory() as output:
            csv = Path(output) / 'counts.csv'
            csv.write_text(COUNTS + 'site,in,08:00,08:15,10,vehicles,local survey\n')
            readings = read_counts(csv)
            result = add_count_traffic(network, routes, b'<additional/>', readings, mapping, 17)
            self.assertEqual(result, add_count_traffic(network, routes, b'<additional/>', readings, mapping, 17))
            self.assertEqual(len(ET.fromstring(result[0]).findall('vehicle')), 10)
            self.assertIsNotNone(ET.fromstring(result[0]).find("./vehicle[@id='existing']"))
            self.assertEqual(result[2][0]['added_passenger_equivalents'], 9)
            csv.write_text(COUNTS + 'site,in,08:00,08:15,10,vehicles,one\nsite,in,08:10,08:20,9,vehicles,two\n')
            with self.assertRaisesRegex(ValueError, 'overlap'):
                read_counts(csv)

    def test_line_intake_preserves_stop_order_and_after_midnight_service(self):
        with tempfile.TemporaryDirectory() as output:
            feed = Path(output) / 'schedule.zip'
            with ZipFile(feed, 'w') as archive:
                archive.writestr('agency.txt', 'agency_id,agency_timezone\nSTCP,Europe/Lisbon\n')
                archive.writestr('routes.txt', 'agency_id,route_id,route_short_name,route_type\nSTCP,r,600,3\n')
                archive.writestr('calendar_dates.txt', 'service_id,date,exception_type\ns,20260708,1\n')
                archive.writestr('trips.txt', 'route_id,service_id,trip_id,shape_id,direction_id\nr,s,t,g,1\n')
                archive.writestr('stop_times.txt', 'trip_id,arrival_time,departure_time,stop_id,stop_sequence,timepoint\n'
                                 't,24:12:00,24:12:00,a,2,1\nt,24:10:00,24:10:00,b,1,1\n')
                archive.writestr('stops.txt', 'stop_id,stop_name,stop_lat,stop_lon\na,A,41.1,-8.6\nb,B,41.2,-8.7\n')
                archive.writestr('shapes.txt', 'shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n'
                                 'g,41.2,-8.7,1\ng,41.1,-8.6,2\n')
            reference, tables = freeze(feed, '600', date(2026, 7, 8), 'STCP')
            self.assertEqual(reference['trips'][0]['calls'][0]['arrival'], 24 * 3600 + 600)
            self.assertEqual(next(iter(reference['patterns'].values()))['stop_ids'], ['b', 'a'])
            self.assertEqual(reference['bounds_lon_lat'], [-8.7, 41.1, -8.6, 41.2])
            self.assertEqual(len(tables['trips.txt']), 1)
            with self.assertRaisesRegex(ValueError, 'No scheduled service'):
                freeze(feed, '600', date(2026, 7, 9), 'STCP')
