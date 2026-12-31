# Review upstream guide drift

WiiReady is a companion to the live [Wii Hacks Guide](https://wii.hacks.guide/get-started), not a frozen
replacement. Its [Guide_Wii source](https://github.com/hacks-guide/Guide_Wii) can change independently
of this repository. Read the current model-specific page before each console procedure. If it cannot
be read, stop that procedure rather than using a remembered recipe. Computer-only synthetic tests can continue.

## Maintainer review

Before changing a route, manifest or console instruction, and before any release:

1. Read the current upstream pages linked by the affected path. Begin with Get Started for model routing;
   follow its links rather than guessing a new URL. Include the pages for recovery, system files and loaders
   if the change touches those steps.
2. Compare prerequisites, model/region support, sequence, downloads and warnings with `AGENTS.md`,
   `docs/playbook.md`, the relevant topic docs, `src/wiiready/onboarding.py`, checkpoint descriptions in
   `src/wiiready/__main__.py`, and affected `packages/` manifests. A new upstream version is not permission
   to change a hash or execute a download.
3. Use upstream source history to inspect changes since the last recorded review, if one exists. Record
   the exact upstream commit reviewed and page URLs in the change description, with the date, affected
   local files and what was checked. If there is no prior baseline, say so and review current pages directly.
   A changed commit alone is a review signal, not proof that WiiReady is incompatible.
4. Resolve discrepancies using the live model-specific guide. If unresolved, document the blocker and
   leave that procedure pending. Do not auto-update recipes, loosen model gates or substitute another
   model's recovery instructions. If wording or pins change, rerun applicable synthetic tests and scenarios.

A review record contains only public guide references and findings, never private session data. A record
of “checked links” alone does not establish that the instructions are still correct. No automated upstream
drift monitor is currently installed.

## Last review: 2026-12-30

| Source | Commit | Used for |
| --- | --- | --- |
| [Guide_Wii](https://github.com/hacks-guide/Guide_Wii) | `a79d4a6d723b04195339d820a1178b2aece3b729` | Routes, recovery limits, cIOS versions, loader links |
| [wii-exploits](https://github.com/ioncodes/wii-exploits) | `e6c46c26fce53b557863cad0d8b045cf260abd5d` | Contentbomb package and menu support |
| [ModMii](https://github.com/modmii/modmii.github.io) | `0948947b2994ab47f8a2300a4565a8114c7f89f5` | Windows requirements and SysCheck Updater |
| [RiftWii](https://github.com/KakarottoCake/Riftwii) | `24a1791dc777624e3a22e7bf80a81734aa44eb5f` | Optional mod loader |

Guide pages read: `get-started`, `contentbomb`, `str2hax`, `modmii`, `legacy-exploits`, `hbc`, `hackmii`, `nand-backup`,
`priiloader`, `cios`, `loaders`, `dump-games`, `backups`, `syscheck` and `faq`. This was a source review. No console was used.

- The guide moved its SD route from Wilbrand to Contentbomb. Routing, docs and a package pin changed to match.
- The original-Wii d2x v11-beta3 slots and four base-IOS versions still match this repository.
- `wii-loaders` now redirects to `loaders`. Links in the docs changed. The two in `manual_steps` stay as they are:
  step URLs are part of the saved plan digest, so editing them would invalidate people's saved progress.
- This ModMii commit has no Contentbomb option; its Wii SD route is still Wilbrand.
- The savegame exploits in `wii-exploits` need a specific game disc and region. They are not offered as a route.

To start the next review, clone Guide_Wii and list what changed since this one:

```sh
git diff --stat a79d4a6d723b04195339d820a1178b2aece3b729..HEAD -- docs/*.md docs/_include
```
