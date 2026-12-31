import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from wiiready.onboarding import start, render, shopping
from wiiready.__main__ import profile, evidence


class OnboardingTests(unittest.TestCase):
    def test_shopping_does_not_ask_for_unowned_console_or_create_evidence(self):
        result = shopping()
        self.assertEqual(result['status'], 'shopping')
        self.assertEqual(len(result['questions']), 3)
        self.assertNotIn('profile_draft', result)
        self.assertNotIn('evidence_draft', result)
        self.assertNotIn('observations', result)
        self.assertFalse(result['reference_plan_scope'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['installation_supported'])
        self.assertIn('budget', render(result))
        self.assertNotIn('Homebrew Channel open', render(result))

    def test_cli_shopping_plain_json_and_conflicting_mode(self):
        with tempfile.TemporaryDirectory() as folder:
            env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'src'))
            command = [sys.executable, '-m', 'wiiready', 'start', '--shopping']
            for extra in [[], ['--json']]:
                result = subprocess.run(command + extra, cwd=folder, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                if extra: self.assertEqual(json.loads(result.stdout)['status'], 'shopping')
                else: self.assertIn('budget', result.stdout)
            rejected = subprocess.run(command + ['--answers', 'missing.json'], cwd=folder, env=env, capture_output=True, text=True)
            self.assertEqual(rejected.returncode, 2)
            self.assertIn('not allowed with argument', rejected.stderr)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_empty_intake_does_not_invent_console_or_test_evidence(self):
        result = start()
        self.assertEqual(len(result['questions']), 9)
        self.assertEqual(result['evidence_draft']['menu'], 'unknown')
        self.assertFalse(result['reference_plan_scope'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['installation_supported'])
        self.assertIn('Ask next:', render(result))
        for question, prefix in zip(result['questions'][:3], ['What console', 'Which computer', 'Does the Homebrew']):
            self.assertTrue(question.startswith(prefix))
        next_round = start({'model': 'original', 'computer': 'macos', 'homebrew': 'no'})
        self.assertTrue(next_round['questions'][0].startswith('What full version'))

    def test_routes_and_drafts(self):
        base = {'model': 'original', 'menu': '4.3U', 'homebrew': 'no', 'sd': 'yes'}
        for computer, suffix in [('windows', 'modmii'), ('macos', 'contentbomb'), ('linux', 'contentbomb')]:
            with self.subTest(computer=computer):
                result = start(dict(base, computer=computer, gamecube='yes'))
                self.assertTrue(result['route']['source'].endswith(suffix))
                profile(result['profile_draft'])
                evidence(result['evidence_draft'])
                self.assertEqual(result['profile_draft']['gamecube'], 'review')
                self.assertEqual(result['profile_draft']['autoboot'], 'off')
                self.assertEqual(result['profile_draft']['output'], 'preserve')
                self.assertFalse(result['installation_supported'])

    def test_windows_guidance_preserves_model_and_approval_limits(self):
        for model in ['original', 'family', 'mini', 'vwii', 'unknown']:
            with self.subTest(model=model):
                result = start({'model': model, 'computer': 'windows'})
                text = render(result)
                self.assertNotIn('requires POSIX', text)
                self.assertIn('native Windows file preparation', text)
                self.assertIn('original-Wii selection', text)
                self.assertIn('destination and exact plan approval', text)
                self.assertIn('Console steps remain manual', text)
                self.assertFalse(result['write_authorized'])
                self.assertFalse(result['installation_supported'])

    def test_other_models_never_receive_original_wii_route(self):
        for model in ['family', 'mini', 'vwii', 'unknown']:
            result = start({'model': model, 'computer': 'windows', 'menu': '4.3U', 'homebrew': 'no'})
            self.assertFalse(result['reference_plan_scope'])
            self.assertNotIn('modmii', result['route']['source'])
            self.assertFalse(result['installation_supported'])

    def test_existing_or_unknown_homebrew_is_not_fresh_install(self):
        for homebrew in ['yes', 'unknown']:
            result = start({'model': 'original', 'computer': 'windows', 'menu': '4.3U', 'homebrew': homebrew})
            self.assertTrue(result['route']['source'].endswith('get-started'))

    def test_existing_homebrew_is_inventory_first_for_every_model(self):
        for model in ['original', 'family', 'mini', 'vwii', 'unknown']:
            with self.subTest(model=model):
                result = start({'model': model, 'homebrew': 'yes', 'computer': 'windows', 'menu': '4.3U'})
                self.assertIn('inventory', result['route']['instruction'])
                self.assertTrue(result['route']['source'].endswith('get-started'))
                self.assertFalse(result['installation_supported'])

    def test_non_reference_region_does_not_gain_planner_support(self):
        result = start({'model': 'original', 'menu': '4.3E', 'computer': 'macos', 'homebrew': 'no', 'sd': 'yes'})
        self.assertTrue(result['route']['source'].endswith('contentbomb'))
        self.assertEqual(result['profile_draft']['region'], 'E')
        self.assertFalse(result['reference_plan_scope'])

    def test_sd_route_covers_every_released_menu_from_2_0(self):
        base = {'model': 'original', 'computer': 'linux', 'homebrew': 'no', 'sd': 'yes'}
        for menu in ['2.0J', '2.2E', '3.4U', '3.5K', '4.1K', '4.3E']:
            with self.subTest(menu=menu):
                result = start(dict(base, menu=menu))
                self.assertTrue(result['route']['source'].endswith('/contentbomb'))
                evidence(result['evidence_draft'])
        self.assertTrue(start(dict(base, menu='1.0U'))['route']['source'].endswith('get-started'))
        self.assertTrue(start(dict(base, menu='2.2U', computer='windows'))['route']['source'].endswith('/contentbomb'))

    def test_only_released_menu_and_region_pairs_are_accepted(self):
        released = {'1.0': 'UEJ', '2.0': 'UEJ', '2.1': 'E', '2.2': 'UEJ', '3.0': 'UEJ', '3.1': 'UEJ', '3.2': 'UEJ',
                    '3.3': 'UEJK', '3.4': 'UEJ', '3.5': 'K', '4.0': 'UEJ', '4.1': 'UEJK', '4.2': 'UEJK', '4.3': 'UEJK'}
        for number in [str(a) + '.' + str(b) for a in range(6) for b in range(10)]:
            for region in 'UEJK':
                with self.subTest(menu=number + region):
                    answers = {'model': 'original', 'computer': 'linux', 'homebrew': 'no', 'sd': 'yes', 'menu': number + region}
                    if region in released.get(number, ''):
                        evidence(start(answers)['evidence_draft'])
                    else:
                        with self.assertRaisesRegex(ValueError, 'Wii Settings'): start(answers)
                        draft = dict(start(dict(answers, menu='4.3U'))['evidence_draft'], menu=number + region)
                        with self.assertRaises(ValueError): evidence(draft)

    def test_2x_sd_route_states_card_limits_up_front(self):
        base = {'model': 'original', 'computer': 'linux', 'homebrew': 'no', 'sd': 'yes'}
        for model in ['original', 'family']:
            notes = ' '.join(start(dict(base, model=model, menu='2.2U'))['notes'])
            self.assertIn('Archive attribute', notes)
            self.assertIn('2 GB', notes)
        self.assertNotIn('Archive attribute', ' '.join(start(dict(base, menu='3.0U'))['notes']))
        self.assertNotIn('Archive attribute', ' '.join(start(dict(base, menu='2.2U', sd='no'))['notes']))

    def test_family_on_windows_is_told_about_modmii_without_being_routed_there(self):
        base = {'model': 'family', 'menu': '4.3U', 'homebrew': 'no', 'sd': 'yes'}
        windows = start(dict(base, computer='windows'))
        self.assertTrue(windows['route']['source'].endswith('/contentbomb'))
        self.assertIn('guide also offers ModMii', ' '.join(windows['notes']))
        for answers in [dict(base, computer='linux'), dict(base, computer='windows', homebrew='yes')]:
            self.assertNotIn('guide also offers ModMii', ' '.join(start(answers)['notes']))

    def test_no_or_unknown_sd_and_family_routes(self):
        base = {'model': 'original', 'computer': 'linux', 'homebrew': 'no', 'menu': '4.3U'}
        self.assertTrue(start(dict(base, sd='no'))['route']['source'].endswith('/str2hax'))
        self.assertTrue(start(base)['route']['source'].endswith('get-started'))
        family = start(dict(base, model='family', sd='yes'))
        self.assertTrue(family['route']['source'].endswith('/contentbomb'))
        self.assertIn('preparation stay blocked', family['route']['instruction'])
        self.assertIn('do not count on restoring', ' '.join(family['notes']))
        self.assertNotIn('do not count on restoring', ' '.join(start(base)['notes']))

    def test_homebrew_checkpoint_prepares_only_the_selected_route(self):
        from wiiready.__main__ import journey
        answers = {'model': 'original', 'menu': '4.3U', 'homebrew': 'no', 'sd': 'yes', 'storage': 'sd'}
        for computer, sd, manifests, text in [
                ('linux', 'yes', ['packages/contentbomb.yaml'], 'Contentbomb'),
                ('linux', 'no', [], 'DNS'), ('windows', 'yes', [], 'ModMii'), ('windows', 'no', [], 'ModMii')]:
            with self.subTest(computer=computer, sd=sd):
                chosen = dict(answers, computer=computer, sd=sd, storage='usb-hdd')
                preparation = self.at_homebrew(journey(chosen), chosen)['next_checkpoint']['computer_preparation']
                self.assertEqual(preparation['manifests'], manifests)
                self.assertIn(text, preparation['instruction'])

    def at_homebrew(self, session, answers):
        from wiiready.__main__ import journey
        while session['next_checkpoint']['id'] != 'homebrew':
            step = session['next_checkpoint']
            session = journey(answers, session, step['id'], step['required_evidence'])
        return session

    def test_resumed_session_keeps_the_route_it_was_saved_with(self):
        from wiiready.__main__ import journey
        for sd, old, new, manifests in [('yes', 'wilbrand', 'contentbomb', ['packages/hackmii.yaml']),
                                        ('no', 'get-started', 'str2hax', [])]:
            with self.subTest(sd=sd):
                answers = {'model': 'original', 'menu': '4.3U', 'homebrew': 'no', 'sd': sd,
                           'storage': 'usb-hdd', 'computer': 'linux'}
                fresh = journey(answers)
                self.assertTrue(fresh['guide_route']['source'].endswith('/' + new))
                # Output saved before the guide changed: same state, older route.
                saved = dict(fresh, guide_route={'instruction': 'old text', 'source': 'https://wii.hacks.guide/' + old})
                result = self.at_homebrew(journey(answers, saved), answers)
                self.assertTrue(result['guide_route']['source'].endswith('/' + old))
                self.assertIn(new, result['guide_route']['instruction'].lower())
                self.assertNotIn('old text', result['guide_route']['instruction'])
                self.assertEqual(result['next_checkpoint']['computer_preparation']['manifests'], manifests)
                self.assertEqual(result['state']['plan_digest'], fresh['state']['plan_digest'])
                done = journey(dict(answers, homebrew='yes'), result, 'homebrew', 'console-tested')
                self.assertEqual(done['next_checkpoint']['id'], 'backup')

    def test_saved_route_is_never_trusted_beyond_the_known_older_routes(self):
        from wiiready.__main__ import journey
        answers = {'model': 'original', 'menu': '4.3U', 'homebrew': 'no', 'sd': 'yes', 'storage': 'sd', 'computer': 'linux'}
        fresh = journey(answers)
        for route in [None, [], 'https://wii.hacks.guide/wilbrand', {}, {'source': []},
                      {'source': 'https://example.com/wilbrand'}, {'source': 'https://wii.hacks.guide/get-started'}]:
            with self.subTest(route=route):
                self.assertEqual(journey(answers, dict(fresh, guide_route=route))['guide_route'], fresh['guide_route'])
        windows = dict(answers, computer='windows')
        saved = dict(journey(windows), guide_route={'source': 'https://wii.hacks.guide/wilbrand'})
        self.assertTrue(journey(windows, saved)['guide_route']['source'].endswith('/modmii'))

    def test_old_menu_and_storage_warnings(self):
        result = start({'model': 'original', 'menu': '3.2U', 'storage': 'usb-flash'})
        self.assertIn('2 GB', ' '.join(result['notes']))
        self.assertIn('unpredictable', ' '.join(result['notes']))
        result = start({'storage': 'sd', 'cable': 'adapter'})
        self.assertIn('supports Wii games on SD', ' '.join(result['notes']))
        self.assertIn('does not prove', ' '.join(result['notes']))

    def test_unknown_homebrew_never_selects_fresh_exploit(self):
        for model in ['original', 'family', 'mini', 'vwii', 'unknown']:
            result = start({'model': model, 'homebrew': 'unknown', 'menu': '4.3U', 'computer': 'windows'})
            self.assertIn('Check whether', result['route']['instruction'])
            self.assertTrue(result['route']['source'].endswith('get-started'))

    def test_mini_does_not_recommend_sd(self):
        for storage in ['unknown', 'sd', 'usb-flash']:
            result = start({'model': 'mini', 'storage': storage, 'sd': 'yes'})
            notes = ' '.join(result['notes'])
            self.assertIn('no SD slot', notes)
            if storage == 'sd':
                self.assertIn('does not fit', notes)
            else:
                self.assertNotIn('does not fit', notes)
            self.assertNotIn('supports Wii games on SD', notes)
            self.assertNotIn('Choose SD', notes)
            self.assertNotIn('Do you have an SD card', ' '.join(result['questions']))

    def test_mini_sd_ownership_does_not_conflict_with_usb_selection(self):
        result = start({'model': 'mini', 'sd': 'yes', 'storage': 'usb-hdd'})
        self.assertNotIn('revise', ' '.join(result['notes']))
        self.assertIn('no SD slot', ' '.join(result['notes']))

    def test_pre_3_menu_gets_review_not_identification_or_exploit(self):
        for computer in ['windows', 'macos', 'linux']:
            for menu, sd in [('1.0U', 'yes'), ('2.2U', 'no'), ('2.2U', 'unknown')]:
                with self.subTest(computer=computer, menu=menu, sd=sd):
                    result = start({'model': 'original', 'menu': menu, 'homebrew': 'no', 'sd': sd, 'computer': computer})
                    self.assertIn('pre-3.0', result['route']['instruction'])
                    self.assertTrue(result['route']['source'].endswith('get-started'))
                    self.assertFalse(result['reference_plan_scope'])

    def test_invalid_fields_types_and_values_rejected(self):
        for answers in [[], {'serial': 'private'}, {'model': []}, {'menu': None}, {'menu': '4.3'},
                        {'gamecube': True}, {'computer': 'Windows'}, {'menu': '4.3U\n'}]:
            with self.subTest(answers=answers), self.assertRaises(ValueError):
                start(answers)

    def test_cli_reads_private_answers_without_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'answers.json'
            path.write_text(json.dumps({'model': 'original', 'menu': '4.3U'}))
            before = path.read_bytes()
            env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'src'))
            run = subprocess.run([sys.executable, '-m', 'wiiready', 'start', '--answers', str(path), '--json'],
                                 cwd=folder, env=env, text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertFalse(json.loads(run.stdout)['write_authorized'])
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(list(Path(folder).iterdir()), [path])
            path.write_text('{"model":"original","model":"mini"}')
            run = subprocess.run([sys.executable, '-m', 'wiiready', 'start', '--answers', str(path)],
                                 cwd=folder, env=env, text=True, capture_output=True)
            self.assertEqual(run.returncode, 2)
            self.assertNotIn('Traceback', run.stderr)


class JourneyTests(unittest.TestCase):
    def setUp(self):
        self.answers = {'model': 'original', 'menu': '4.3U', 'computer': 'windows', 'homebrew': 'yes',
                        'sd': 'yes', 'storage': 'sd', 'display': 'hd', 'cable': 'component', 'gamecube': 'yes'}

    def test_complete_portable_session_requires_observed_checkpoints(self):
        from wiiready.__main__ import journey
        result = journey(self.answers)
        expected = [('review', 'user-confirmed'), ('storage-review', 'user-confirmed'),
                    ('homebrew', 'console-tested'), ('backup', 'user-confirmed'),
                    ('recovery', 'console-tested'), ('cios', 'user-confirmed'),
                    ('loader', 'console-tested'), ('wii-test', 'console-tested'), ('gamecube-test', 'console-tested')]
        for checkpoint, level in expected:
            self.assertEqual(result['next_checkpoint']['id'], checkpoint)
            result = journey(self.answers, result, checkpoint, level)
            self.assertFalse(result['write_authorized'])
            self.assertFalse(result['inspection_performed'])
            self.assertFalse(result['installation_supported'])
        self.assertIsNone(result['next_checkpoint'])
        self.assertEqual(result['status'], 'manual-checkpoints-complete')

    def test_session_rejects_skips_changed_answers_and_other_models(self):
        from wiiready.__main__ import journey
        result = journey(self.answers)
        with self.assertRaises(ValueError): journey(self.answers, result, 'loader', 'console-tested')
        result = journey(self.answers, result, 'review', 'user-confirmed')
        with self.assertRaises(ValueError): journey(dict(self.answers, storage='usb-hdd'), result)
        with self.assertRaises(ValueError): journey(self.answers, result, 'storage-review', 'console-tested')
        for model in ['family', 'mini', 'vwii', 'unknown']:
            with self.assertRaises(ValueError): journey(dict(self.answers, model=model))
        with self.assertRaises(ValueError): journey(dict(self.answers, menu='4.3E'))
        with self.assertRaises(ValueError): journey({})
        self.assertEqual(len(result['state']['completed']), 1)

    def test_unknown_video_and_optional_gamecube_do_not_block_start(self):
        from wiiready.__main__ import journey
        answers = dict(self.answers, display='unknown', cable='unknown', gamecube='unknown')
        result = journey(answers)
        self.assertEqual(result['next_checkpoint']['id'], 'review')
        self.assertEqual(result['observations']['display'], 'unknown')
        self.assertFalse(result['write_authorized'])
        self.assertEqual(len([line for line in render(start()).split('For this setup:')[0].splitlines() if line.startswith('- ')]), 3)

    def test_computer_and_completed_installation_progress_preserve_session(self):
        from wiiready.__main__ import journey
        answers = dict(self.answers, homebrew='no')
        result = journey(answers)
        original_route = result['guide_route']
        original_digest = result['state']['plan_digest']
        for checkpoint in ['review', 'storage-review']:
            result = journey(answers, result, checkpoint, 'user-confirmed')
        answers.update(computer='macos', homebrew='yes')
        result = journey(answers, result, 'homebrew', 'console-tested')
        self.assertEqual(result['next_checkpoint']['id'], 'backup')
        self.assertEqual(result['guide_route'], original_route)
        self.assertEqual(result['state']['plan_digest'], original_digest)
        result = journey(dict(answers, computer='linux'), result)
        self.assertEqual(len(result['state']['completed']), 3)
        self.assertEqual(result['guide_route'], original_route)
        with self.assertRaises(ValueError): journey(dict(answers, homebrew='no'), result)
        with self.assertRaises(ValueError): journey(dict(answers, cable='adapter'), result)

    def test_homebrew_transition_requires_checkpoint_and_legacy_state_resumes(self):
        from wiiready.__main__ import journey
        answers = dict(self.answers, homebrew='no')
        result = journey(answers)
        del result['baseline_answers']  # Previous CLI output had no explicit baseline.
        with self.assertRaises(ValueError): journey(dict(answers, homebrew='yes'), result)
        result = journey(dict(answers, computer='linux'), result, 'review', 'user-confirmed')
        self.assertEqual(result['next_checkpoint']['id'], 'storage-review')
        self.assertEqual(result['baseline_answers']['computer'], 'windows')
        with self.assertRaises(ValueError):
            journey(dict(answers, homebrew='yes'), result, 'homebrew', 'console-tested')

    def test_identifying_unknown_display_and_cable_preserves_progress(self):
        from wiiready.__main__ import journey
        answers = dict(self.answers, display='unknown', cable='unknown')
        saved = journey(answers, checkpoint='review', level='user-confirmed')
        original = copy.deepcopy(saved)
        answers.update(display='hd', cable='component')
        result = journey(answers, saved)
        self.assertEqual(result['state'], saved['state'])
        self.assertEqual(saved, original)
        self.assertEqual(result['baseline_answers']['display'], 'unknown')
        self.assertEqual(journey(answers, result)['state'], result['state'])
        for changes in [{'display': 'crt'}, {'cable': 'adapter'}, {'cable': 'unknown'}, {'storage': 'usb-hdd'}]:
            with self.assertRaises(ValueError): journey(dict(answers, **changes), result)

    def test_gamecube_can_be_added_after_wii_completion_without_repeating_setup(self):
        from wiiready.__main__ import journey
        for initial_goal in ['no', 'unknown']:
            answers = dict(self.answers, gamecube=initial_goal)
            saved = journey(answers)
            while saved['next_checkpoint']:
                step = saved['next_checkpoint']
                saved = journey(answers, saved, step['id'], step['required_evidence'])
            original = copy.deepcopy(saved)
            answers['gamecube'] = 'yes'
            result = journey(answers, saved)
            self.assertEqual(result['next_checkpoint']['id'], 'gamecube-test')
            self.assertEqual(result['state']['completed'], saved['state']['completed'])
            self.assertNotEqual(result['state']['plan_digest'], saved['state']['plan_digest'])
            self.assertEqual(saved, original)
            self.assertEqual(journey(answers, result)['state'], result['state'])
            with self.assertRaises(ValueError): journey(answers, result, 'gamecube-test', 'user-confirmed')
            complete = journey(answers, result, 'gamecube-test', 'console-tested')
            self.assertIsNone(complete['next_checkpoint'])
            with self.assertRaises(ValueError): journey(dict(answers, gamecube='no'), complete)

    def test_extension_validates_existing_evidence_and_never_skips_pending_steps(self):
        from wiiready.__main__ import journey
        answers = dict(self.answers, gamecube='no')
        saved = journey(answers, checkpoint='review', level='user-confirmed')
        added = dict(answers, gamecube='yes')
        self.assertEqual(journey(added, saved)['next_checkpoint']['id'], 'storage-review')
        with self.assertRaises(ValueError): journey(added, saved, 'gamecube-test', 'console-tested')
        corrupt = copy.deepcopy(saved); corrupt['state']['plan_digest'] = '0' * 64
        with self.assertRaises(ValueError): journey(added, corrupt)
        corrupt = copy.deepcopy(saved); corrupt['state']['completed'][0]['evidence'] = 'console-tested'
        with self.assertRaises(ValueError): journey(added, corrupt)
        corrupt = copy.deepcopy(saved); corrupt['observations']['homebrew'] = 'no'
        with self.assertRaises(ValueError): journey(dict(added, homebrew='no'), corrupt)

    def test_network_observation_is_retained_overridden_and_clearable(self):
        from wiiready.__main__ import journey
        saved = journey(self.answers, wii_network='online')
        self.assertEqual(journey(self.answers, saved)['wii_network'], 'online')
        changed = journey(self.answers, saved, wii_network='offline')
        self.assertEqual(changed['wii_network'], 'offline')
        self.assertEqual(changed['state'], saved['state'])
        self.assertEqual(journey(self.answers, changed, wii_network='unknown')['wii_network'], 'unknown')
        legacy = dict(saved); del legacy['wii_network']
        self.assertEqual(journey(self.answers, legacy)['wii_network'], 'unknown')
        with self.assertRaises(ValueError): journey(self.answers, dict(saved, wii_network='invalid'))

    def test_cli_can_resume_saved_output_on_any_host_without_inspection(self):
        with tempfile.TemporaryDirectory() as folder:
            answers = Path(folder) / 'answers.json'
            saved = Path(folder) / 'progress.json'
            answers.write_text(json.dumps(self.answers))
            env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'src'))
            command = [sys.executable, '-m', 'wiiready', 'journey', '--answers', str(answers)]
            first = subprocess.run(command + ['--wii-network', 'online'], cwd=folder, env=env, text=True, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            saved.write_text(first.stdout)
            second = subprocess.run(command + ['--state', str(saved), '--checkpoint', 'review', '--level', 'user-confirmed'],
                                    cwd=folder, env=env, text=True, capture_output=True)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(json.loads(second.stdout)['next_checkpoint']['id'], 'storage-review')
            self.assertEqual(json.loads(second.stdout)['wii_network'], 'online')
            self.assertEqual(saved.read_text(), first.stdout)
            self.assertEqual(set(p.name for p in Path(folder).iterdir()), {'answers.json', 'progress.json'})


class CheckpointPreparationTests(unittest.TestCase):
    def test_working_homebrew_skips_installer_and_first_game_offers_optional_dumper(self):
        from wiiready.__main__ import checkpoint_preparation, journey
        self.assertEqual(checkpoint_preparation('homebrew', 'unknown', 'yes')['manifests'], [])
        self.assertEqual(checkpoint_preparation('homebrew', 'unknown', 'no')['manifests'], ['packages/hackmii.yaml'])
        first_game = checkpoint_preparation('wii-test', 'online')
        self.assertEqual(first_game['manifests'], ['packages/cleanrip.yaml'])
        self.assertIn('Skip CleanRip', first_game['instruction'])
        answers = dict(model='original', menu='4.3U', computer='macos', homebrew='yes', sd='yes', storage='sd', gamecube='no')
        session = journey(answers)
        for checkpoint in ['review', 'storage-review']:
            session = journey(answers, session, checkpoint, 'user-confirmed')
        self.assertEqual(session['next_checkpoint']['computer_preparation']['manifests'], [])
        while session['next_checkpoint']:
            next_step = session['next_checkpoint']
            self.assertNotEqual(next_step['id'], 'gamecube-test')
            session = journey(answers, session, next_step['id'], next_step['required_evidence'])
        self.assertEqual(session['status'], 'manual-checkpoints-complete')

    def test_cios_guidance_only_requests_offline_files_when_needed(self):
        from wiiready.__main__ import checkpoint_preparation
        unknown = checkpoint_preparation('cios', 'unknown')
        self.assertIn('Ask one question', unknown['instruction'])
        online = checkpoint_preparation('cios', 'online')
        self.assertNotIn('base_ios', online)
        offline = checkpoint_preparation('cios', 'offline')
        self.assertEqual([(x['ios'], x['version']) for x in offline['base_ios']],
                         [(38, 4123), (56, 5661), (57, 5918), (58, 6175)])
        self.assertIn('specific approval', offline['instruction'])
        self.assertEqual(offline['manifests'], ['packages/d2x-cios-installer.yaml'])

    def test_current_checkpoint_points_to_real_manifests_without_advancing(self):
        from wiiready.__main__ import checkpoint_preparation, journey
        root = Path(__file__).resolve().parents[1]
        for checkpoint in ['homebrew', 'backup', 'recovery', 'cios', 'loader', 'wii-test', 'gamecube-test']:
            for manifest in checkpoint_preparation(checkpoint, 'unknown')['manifests']:
                self.assertTrue((root / manifest).is_file())
        answers = {
            'model': 'original', 'menu': '4.3U', 'computer': 'windows', 'homebrew': 'yes', 'sd': 'yes', 'storage': 'sd'}
        result = journey(answers, wii_network='online')
        updated = journey(answers, result, wii_network='offline')
        self.assertEqual(updated['state'], result['state'])
        self.assertFalse(updated['write_authorized'])
