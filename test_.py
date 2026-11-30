import unittest
from unittest import mock

import steamspypi

import compute_bayesian_average
import load_data
import remove_noise

FAKE_STEAMSPY_DATA = {
    '10': {
        'appid': 10,
        'name': 'Game A',
        'developer': 'Valve',
        'publisher': 'Valve',
        'initialprice': 1999,
        'positive': 900,
        'negative': 100,
    },
    '20': {
        'appid': 20,
        'name': 'Game B',
        'developer': 'CAPCOM CO., LTD., Valve',
        'publisher': 'CAPCOM CO., LTD.',
        'initialprice': 0,
        'positive': 800,
        'negative': 200,
    },
    '30': {
        'appid': 30,
        'name': 'Game C (no reviews)',
        'developer': 'Nobody',
        'publisher': 'Nobody',
        'initialprice': 0,
        'positive': 0,
        'negative': 0,
    },
}


def load_fake_filtered_data() -> load_data.FilteredData:
    with mock.patch.object(
        load_data,
        'load_steamspy_data',
        return_value=FAKE_STEAMSPY_DATA,
    ):
        return load_data.load_filtered_data()


class TestLoadDataMethods(unittest.TestCase):
    def test_get_data_path(self):
        self.assertEqual(load_data.get_data_path(), 'data/')

    def test_get_steamdb_filename(self):
        self.assertEqual(load_data.get_steamdb_filename(), 'data/steamdb.txt')

    def test_get_steamspy_filename(self):
        filename = load_data.get_steamspy_filename()
        self.assertRegex(filename, r'^data/\d{8}_steamspy\.json$')

    def test_load_steamdb_data(self):
        self.assertGreater(len(load_data.load_steamdb_data(verbose=True)), 0)

    def test_load_steamspy_data(self):
        with mock.patch.object(
            steamspypi,
            'load',
            return_value=FAKE_STEAMSPY_DATA,
        ) as mocked_load:
            data = load_data.load_steamspy_data()
        self.assertGreater(len(data), 0)
        mocked_load.assert_called_once_with()

    def test_load_filtered_data(self):
        filtered_data = load_fake_filtered_data()
        # The game with zero reviews is skipped:
        self.assertEqual(len(filtered_data), 2)
        # App IDs are stored as integers:
        self.assertTrue(all(isinstance(app_id, int) for app_id in filtered_data))
        self.assertEqual(filtered_data[10]['name'], 'Game A')

    def test_compare_data(self):
        with mock.patch.object(
            load_data,
            'load_steamspy_data',
            return_value=FAKE_STEAMSPY_DATA,
        ):
            self.assertTrue(load_data.compare_data(verbose=True))

    def test_main(self):
        with mock.patch.object(
            load_data,
            'load_steamspy_data',
            return_value=FAKE_STEAMSPY_DATA,
        ):
            self.assertTrue(load_data.main())


class TestRemoveNoiseMethods(unittest.TestCase):
    def test_split_comma_separated_string(self):
        # A comma inside a name (before a legal-entity suffix) is not a separator:
        self.assertEqual(
            remove_noise.split_comma_separated_string('CAPCOM CO., LTD.'),
            ['CAPCOM CO., LTD.'],
        )
        self.assertEqual(
            remove_noise.split_comma_separated_string(
                'Valve, CAPCOM CO., LTD., Hidden Path Entertainment'
            ),
            ['Valve', 'CAPCOM CO., LTD.', 'Hidden Path Entertainment'],
        )
        self.assertEqual(remove_noise.split_comma_separated_string('Valve'), ['Valve'])
        self.assertEqual(
            remove_noise.split_comma_separated_string('Acme, Inc.'),
            ['Acme, Inc.'],
        )
        self.assertEqual(
            remove_noise.split_comma_separated_string('Foo, Bar, Inc'),
            ['Foo', 'Bar, Inc'],
        )
        # Words merely starting with a suffix-like prefix are still separators:
        self.assertEqual(
            remove_noise.split_comma_separated_string('Foo, Incredible Games'),
            ['Foo', 'Incredible Games'],
        )
        self.assertEqual(
            remove_noise.split_comma_separated_string('Studio A, Studio B'),
            ['Studio A', 'Studio B'],
        )

    def test_is_dangling_suffix(self):
        self.assertTrue(remove_noise.is_dangling_suffix('LTD.'))
        self.assertTrue(remove_noise.is_dangling_suffix('Inc'))
        self.assertFalse(remove_noise.is_dangling_suffix('Valve'))
        self.assertFalse(remove_noise.is_dangling_suffix('CAPCOM CO., LTD.'))

    def test_main(self):
        self.assertTrue(remove_noise.main())


class TestComputeBayesianAverageMethods(unittest.TestCase):
    def test_match_data_by_keyword(self):
        data = load_fake_filtered_data()

        matched_data = compute_bayesian_average.match_data_by_keyword(
            data,
            'developers',
        )

        # The name containing a comma is kept intact, instead of being split into "CAPCOM CO." and "LTD.":
        self.assertEqual(matched_data['CAPCOM CO., LTD.'], [20])
        self.assertEqual(sorted(matched_data['Valve']), [10, 20])
        self.assertNotIn('CAPCOM CO.', matched_data)
        self.assertNotIn('LTD.', matched_data)

    def test_print_ranking(self):
        data = {
            'The Behemoth': {'name': 'The Behemoth', 'bayesian_average': 0.905},
            'Valve': {'name': 'Valve', 'bayesian_average': 0.904},
            'Terry Cavanagh': {'name': 'Terry Cavanagh', 'bayesian_average': 0.888},
            '@unepic_fran': {'name': '@unepic_fran', 'bayesian_average': 0.882},
        }
        ranking = compute_bayesian_average.get_ranking(data)
        self.assertTrue(
            compute_bayesian_average.print_ranking(
                data,
                ranking,
                keyword=None,
                num_elements=3,
                markdown_format=False,
            ),
        )
        self.assertTrue(
            compute_bayesian_average.print_ranking(
                data,
                ranking,
                keyword=None,
                num_elements=3,
                markdown_format=True,
            ),
        )

    def test_main(self):
        with mock.patch.object(
            compute_bayesian_average,
            'load_filtered_data',
            side_effect=lambda verbose=False: load_fake_filtered_data(),
        ):
            self.assertTrue(compute_bayesian_average.main(verbose=True))


if __name__ == '__main__':
    unittest.main()
