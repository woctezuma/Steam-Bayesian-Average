import tempfile
import unittest
from pathlib import Path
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

FAKE_STEAMDB_DATA = {
    10: {
        'name': 'Game A',
        'positive': 900,
        'negative': 100,
        'rating': 90.0,
    },
    20: {
        'name': 'Game B (renamed)',
        'positive': 800,
        'negative': 200,
        'rating': 80.0,
    },
    40: {
        'name': 'Game D',
        'positive': 50,
        'negative': 50,
        'rating': 50.0,
    },
}

FAKE_STEAMDB_TEXT = """AppID Name Positive Negative Rating
10 Game A 1,000 100 90.9%
20 Game B 800 200 80%
"""


def load_fake_filtered_data() -> load_data.FilteredData:
    with mock.patch.object(
        load_data,
        'load_steamspy_data',
        return_value=FAKE_STEAMSPY_DATA,
    ):
        return load_data.load_filtered_data()


class TestLoadDataMethods(unittest.TestCase):
    def test_get_data_path(self):
        with mock.patch.object(load_data.pathlib.Path, 'mkdir') as mocked_mkdir:
            self.assertEqual(load_data.get_data_path(), 'data/')

        mocked_mkdir.assert_called_once_with(parents=True, exist_ok=True)

    def test_get_steamdb_filename(self):
        with mock.patch.object(
            load_data,
            'get_data_path',
            return_value='data/',
        ) as mocked_get_data_path:
            self.assertEqual(load_data.get_steamdb_filename(), 'data/steamdb.txt')

        mocked_get_data_path.assert_called_once_with()

    def test_get_steamspy_filename(self):
        with (
            mock.patch.object(steamspypi, 'get_data_folder', return_value='data/'),
            mock.patch.object(
                steamspypi,
                'get_cached_database_filename',
                return_value='20261219_steamspy.json',
            ),
        ):
            self.assertEqual(
                load_data.get_steamspy_filename(),
                'data/20261219_steamspy.json',
            )

    def test_load_steamdb_data(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            filename = Path(temp_dir) / 'steamdb.txt'
            filename.write_text(FAKE_STEAMDB_TEXT, encoding='utf8')
            with mock.patch.object(
                load_data,
                'get_steamdb_filename',
                return_value=str(filename),
            ):
                data = load_data.load_steamdb_data(verbose=True)

        self.assertEqual(len(data), 2)
        self.assertEqual(
            data[10],
            {
                'name': 'Game A',
                'positive': 1000,
                'negative': 100,
                'rating': 90.9,
            },
        )
        self.assertEqual(data[20]['name'], 'Game B')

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
        with (
            mock.patch.object(
                load_data,
                'load_steamdb_data',
                return_value=FAKE_STEAMDB_DATA,
            ),
            mock.patch.object(
                load_data,
                'load_steamspy_data',
                return_value=FAKE_STEAMSPY_DATA,
            ),
        ):
            self.assertTrue(load_data.compare_data(verbose=True))

    def test_main(self):
        with (
            mock.patch.object(
                load_data,
                'load_steamdb_data',
                return_value=FAKE_STEAMDB_DATA,
            ),
            mock.patch.object(
                load_data,
                'load_steamspy_data',
                return_value=FAKE_STEAMSPY_DATA,
            ),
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

    def test_compute_game_raw_score_rejects_zero_votes(self):
        game = {'positive': 0, 'negative': 0}

        with self.assertRaisesRegex(ValueError, 'at least one review'):
            compute_bayesian_average.compute_game_raw_score(game)

    def test_compute_dev_raw_score_rejects_empty_scores(self):
        with self.assertRaisesRegex(ValueError, 'at least one game score'):
            compute_bayesian_average.compute_dev_raw_score({'scores': []})

    def test_choose_prior_rejects_empty_data(self):
        with self.assertRaisesRegex(ValueError, 'empty data'):
            compute_bayesian_average.choose_prior({})

    def test_choose_prior_rejects_zero_vote_games(self):
        data = {10: {'positive': 0, 'negative': 0}}

        with self.assertRaisesRegex(ValueError, 'at least one vote'):
            compute_bayesian_average.choose_prior(data)

    def test_choose_prior_rejects_empty_grouped_scores(self):
        data = {'Valve': {'scores': []}}

        with self.assertRaisesRegex(ValueError, 'at least one vote'):
            compute_bayesian_average.choose_prior(data, keyword='developers')

    def test_main(self):
        with (
            mock.patch.object(
                compute_bayesian_average,
                'load_filtered_data',
                side_effect=lambda verbose=False: load_fake_filtered_data(),
            ),
            mock.patch.object(compute_bayesian_average, 'Path') as mocked_path,
        ):
            self.assertTrue(compute_bayesian_average.main(verbose=True))

        mocked_path.assert_called_once_with('data/game_data.json')
        mocked_path.return_value.open.assert_called_once_with('w', encoding='utf8')

    def test_main_computes_game_ranking_once(self):
        with (
            mock.patch.object(
                compute_bayesian_average,
                'load_filtered_data',
                return_value={},
            ),
            mock.patch.object(
                compute_bayesian_average,
                'run_bayesian_average_workflow',
                return_value=({}, {}, []),
            ) as mocked_workflow,
            mock.patch.object(
                compute_bayesian_average,
                'compute_grouped_ranking',
                return_value=({}, {}),
            ) as mocked_grouped_ranking,
            mock.patch.object(compute_bayesian_average, 'report_ranking'),
            mock.patch.object(compute_bayesian_average, 'Path'),
        ):
            self.assertTrue(compute_bayesian_average.main())

        mocked_workflow.assert_called_once()
        self.assertEqual(mocked_grouped_ranking.call_count, 6)


if __name__ == '__main__':
    unittest.main()
