"""Read-only intake: route observations to guidance, never to automatic installation."""
import re

GUIDE = 'https://wii.hacks.guide/'
# Released version/region pairs: https://wiibrew.org/wiki/System_Menu
MENU = r'(?:(?:1\.0|2\.[02]|3\.[0-4]|4\.[0-3])[UEJ]|2\.1E|(?:3\.[35]|4\.[1-3])K)'
# Sessions saved before the guide changed keep their route. Keyed by the route a new session gets.
EARLIER_ROUTES = {
    GUIDE + 'contentbomb': {
        'instruction': 'Continue with Wilbrand, the route this session was saved with; prepared files still work. Keep the required MAC address private. The guide now recommends Contentbomb for SD cards. To switch, start a new session and review existing card files first; do not mix the two.',
        'source': GUIDE + 'wilbrand'},
    GUIDE + 'str2hax': {
        'instruction': 'Continue with the no-SD route in Get Started, as this session was saved. The guide now names str2hax for this: it needs a Wii internet connection and a DNS change. Arrange appropriate storage for recovery before proceeding.',
        'source': GUIDE + 'get-started'}}
FIELDS = {
    'model': (['original', 'family', 'mini', 'vwii', 'unknown'],
              'What console label do you see: RVL-001 (original), RVL-101 (Family), RVL-201 (mini), or Wii U? Do not share its serial.'),
    'computer': (['windows', 'macos', 'linux', 'unknown'], 'Which computer can you use: Windows, macOS or Linux?'),
    'homebrew': (['yes', 'no', 'unknown'], 'Does the Homebrew Channel open? Existing mods need an inventory before changes.'),
    'sd': (['yes', 'no', 'unknown'], 'Do you have an SD card and a computer card reader?'),
    'storage': (['sd', 'usb-hdd', 'usb-ssd', 'usb-flash', 'unknown'], 'Will games live on SD, a USB hard drive, SSD or flash drive?'),
    'display': (['crt', 'hd', 'unknown'], 'Is the TV a CRT or a modern display? Check its actual input sockets.'),
    'cable': (['composite', 'rgb', 'component', 'adapter', 'unknown'], 'Which cable connects the Wii to the TV? Identify any HDMI adapter separately.'),
    'gamecube': (['yes', 'no', 'unknown'], 'Do you want GameCube games as well as Wii games?'),
}


def resumed_route(route, saved):
    """Keep a known earlier route; saved text and unknown sources are never reused."""
    earlier = EARLIER_ROUTES.get(route['source'])
    if earlier and isinstance(saved, dict) and saved.get('source') == earlier['source']:
        return dict(earlier)
    return route


def start(answers=None):
    if answers is None:
        answers = {}
    if not isinstance(answers, dict) or set(answers) - (set(FIELDS) | {'menu'}):
        raise ValueError('Intake accepts only model, menu, computer, homebrew, sd, storage, display, cable and gamecube')
    values = {key: answers.get(key, 'unknown') for key in FIELDS}
    for key, (choices, _) in FIELDS.items():
        if values[key] not in choices:
            raise ValueError('Invalid intake ' + key)
    menu = answers.get('menu', 'unknown')
    if not isinstance(menu, str) or not re.fullmatch('unknown|' + MENU, menu):
        raise ValueError('Menu must be a released version and region, such as 4.3U, or unknown. Recheck the top-right corner of Wii Settings; 1.0 shows no number')
    values['menu'] = menu
    questions = [question for key, (_, question) in FIELDS.items()
                 if values[key] == 'unknown' and not (values['model'] == 'mini' and key in ('sd', 'storage'))]
    if values['model'] == 'mini' and values['storage'] == 'unknown':
        questions.append('What USB storage do you have for the Wii mini? It has no SD slot.')
    if menu == 'unknown':
        primary_unknowns = sum(values[key] == 'unknown' for key in ('model', 'computer', 'homebrew'))
        questions.insert(primary_unknowns, 'What full version appears at the top right of Wii Settings (for example 4.3E)? Do not update just to match an example.')
    route, url = 'Identify your console before choosing an exploit.', GUIDE + 'get-started'
    model = values['model']
    if values['homebrew'] == 'yes':
        route = 'Already modded: inventory the existing setup first. Do not rerun an exploit or replace cIOS blindly.'
    elif values['homebrew'] == 'unknown':
        route = 'Check whether Homebrew Channel already opens before choosing a fresh-install route.'
    elif model in ('mini', 'vwii'):
        route = {'mini': 'Wii mini: use the dedicated BlueBomb guide; WiiReady installation and package preparation stay blocked.',
                 'vwii': 'Wii U: use the dedicated vWii route; never use original-Wii IOS or recovery instructions.'}[model]
        if model == 'mini':
            url = GUIDE + 'bluebomb'
    elif model in ('original', 'family'):
        if menu == 'unknown':
            route = 'Confirm the menu version before choosing a fresh-install route.'
        elif int(menu[0]) < 2 or (int(menu[0]) < 3 and values['sd'] != 'yes'):
            route = 'This pre-3.0 menu has a reviewed route only for 2.x with an SD card (Contentbomb). Review the current guide; do not update or run an exploit automatically.'
        elif model == 'original' and values['computer'] == 'windows' and int(menu[0]) >= 3:
            route, url = 'Review ModMii for guided Windows preparation; approve running it separately and follow its generated guide.', GUIDE + 'modmii'
        elif values['sd'] == 'yes':
            route, url = 'Review Contentbomb for SD-card setup. It uses the front SD slot and the same files for every supported menu/region; no MAC address is needed.', GUIDE + 'contentbomb'
        elif values['sd'] == 'no':
            route, url = 'Review str2hax for the no-SD route. It needs a Wii internet connection and a DNS change; arrange appropriate storage for recovery before proceeding.', GUIDE + 'str2hax'
        else:
            route = 'Confirm whether you have an SD card and a computer card reader before choosing a route.'
        if model == 'family':
            route = 'Family Edition: ' + route + ' WiiReady installation and package preparation stay blocked.'
    notes = ['No installation or media writes are authorized by this intake.',
             'Preserve current video settings. Optional autoboot comes after recovery and actual gameplay tests.']
    if menu != 'unknown' and int(menu[0]) < 4 and model in ('original', 'family'):
        notes.append('Before System Menu 4.0, the stock menu needs an SD card of 2 GB or less; do not buy a larger card for the exploit stage.')
        if menu[0] == '2' and values['sd'] == 'yes':
            notes.append('On 2.x, Contentbomb tiles appear only if each content.bin has the FAT Archive attribute and no others. WiiReady does not check this; confirm the card size and attributes before the console step.')
    if model == 'family' and url.endswith(('contentbomb', 'str2hax')) and values['computer'] == 'windows' and int(menu[0]) >= 3:
        notes.append('The guide also offers ModMii on Windows for Family Edition. WiiReady suggests the manual route by default; if you choose ModMii, follow its generated guide: ' + GUIDE + 'modmii')
    if url.endswith('modmii'):
        notes.append('ModMii needs 64-bit Windows 8.1 or later. Its Wilbrand option asks for the console MAC address; enter it yourself and keep it private. If you have an SD card and prefer not to run it, Contentbomb is the guide\'s manual alternative: ' + GUIDE + 'contentbomb')
    if model in ('family', 'mini', 'vwii'):
        notes.append('Still make a NAND backup, but do not count on restoring it: a stock unit of this model cannot use the normal BootMii restore. Review its own recovery options and verify Priiloader.')
    if model == 'mini':
        notes.append('Wii mini has no SD slot. SD storage cannot be used directly; use its dedicated USB-based guide. WiiReady preparation remains blocked.')
        if values['storage'] == 'sd':
            notes.append('Your SD choice does not fit a stock Wii mini; revise the storage choice before proceeding.')
    if values['storage'] == 'usb-flash':
        alternative = 'a USB hard drive' if model == 'mini' else 'SD or a USB hard drive'
        notes.append('Choose ' + alternative + ' instead if possible: USB flash-drive reliability is unpredictable.')
    if values['storage'] == 'sd' and model != 'mini':
        notes.append('Current USB Loader GX supports Wii games on SD. The existing disk planner is USB-oriented; do not fabricate a passing inspection for SD.')
    if values['computer'] == 'windows':
        notes.append('WiiReady supports native Windows file preparation with explicit original-Wii selection, destination and exact plan approval. Console steps remain manual; use the reviewed guide/ModMii workflow.')
    if values['gamecube'] == 'yes':
        notes.append('Review Nintendont, controller support and saves separately. A stock Family Edition, mini or vWii cannot dump GameCube discs.')
    if values['cable'] == 'adapter':
        notes.append('Identify the adapter and TV input support before changing output; an HDMI plug does not prove 480p compatibility.')
    region = menu[-1] if menu != 'unknown' else 'unknown'
    profile = {'schema': 1, 'model': model, 'region': region, 'display': values['display'],
               'cable': values['cable'], 'output': 'preserve', 'aspect': 'preserve',
               'loader': 'usb-loader-gx', 'autoboot': 'off',
               'gamecube': 'review' if values['gamecube'] == 'yes' else 'off'}
    evidence = {'schema': 1, 'model': model, 'model_source': 'unknown' if model == 'unknown' else 'user-observation',
                'region': region, 'region_source': 'unknown' if region == 'unknown' else 'user-observation', 'menu': menu}
    return {'status': 'questions-remain' if questions else 'guide-review', 'observations': values,
            'questions': questions, 'route': {'instruction': route, 'source': url}, 'notes': notes,
            'profile_draft': profile, 'evidence_draft': evidence,
            'reference_plan_scope': model == 'original' and menu == '4.3U',
            'write_authorized': False, 'installation_supported': False,
            'next': 'Read docs/playbook.md with your assistant; answer only from observation. Drafts are not inspection or test evidence.'}



def shopping():
    """Start before a console exists, without manufacturing installation evidence."""
    return {'status': 'shopping',
            'route': {'instruction': 'Choose gear before choosing an exploit. Reuse what you own.',
                      'source': GUIDE + 'get-started'},
            'questions': ['What country are you buying in, and what is your total budget?',
                          'What computer, TV inputs, controllers, cables and storage do you already have?',
                          'Do you want Wii games only, or GameCube too, including your own discs and controllers?'],
            'notes': ['Use docs/buying.md for the basket and tradeoffs; check current listings and return policies before naming products.',
                      'An original RVL-001 with a working disc drive and matching power supply is the starting suggestion, not an observed console or compatibility guarantee.',
                      'Confirm included Wii Remote, Nunchuk, sensor bar, cables and storage before buying duplicates. Avoid paying for preloaded games.',
                      'Once you have the console, run start without --shopping and identify its actual model/menu before setup.'],
            'reference_plan_scope': False, 'write_authorized': False, 'installation_supported': False,
            'next': 'Your assistant should compare a short list against your budget and existing gear. No purchase, exploit or installation is authorized.'}


def render(result):
    lines = ['WiiReady — start here', '', result['route']['instruction'], result['route']['source']]
    if result['questions']:
        lines += ['', 'Ask next:'] + ['- ' + q for q in result['questions'][:3]]
        if len(result['questions']) > 3:
            lines.append('Then collect the remaining setup details with your assistant; unknown video settings stay unchanged.')
    lines += ['', 'For this setup:'] + ['- ' + note for note in result['notes']]
    return '\n'.join(lines + ['', result['next']])
