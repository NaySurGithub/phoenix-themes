# Phoenix Themes

**[naysurgithub.github.io/phoenix-themes](https://naysurgithub.github.io/phoenix-themes/)**

A catalog of Discord themes that work in [Discord Phoenix](https://github.com/Vendicated/DiscordPhoenixPatcher), Discord's native client, with the [Sunbird](https://sunbird.tools/) client mod. Each theme gets a preview in the colors Phoenix will really show, and a link you paste in Sunbird.

## Install a theme

1. Install Sunbird from [sunbird.tools](https://sunbird.tools/).
2. On the site, click **Copy link** on a theme.
3. In Discord, open **Settings → Sunbird → Themes**, click **Install from URL** and paste the link.

## How it works

Phoenix has no web page inside, so a classic Discord theme can't restyle it. Phoenix does use the same color tokens as Discord's web client (`--background-base-low`, `--text-default`…), and Sunbird applies the ones a `.theme.css` sets. Many themes still don't come across as they are, because most of them load their real stylesheet with `@import`, which Sunbird does not follow.

Every day, a GitHub Actions run:

1. collects themes from the BetterDiscord store and from GitHub (every repository under the theme topics, and repositories with themes made for Phoenix, listed in [`sources.json`](sources.json)), including Vencord themes kept as plain `.css` files when they carry a theme header;
2. follows each theme's `@import`s into one stylesheet;
3. reads it with **Sunbird's own theme parser** ([`tools/evaltool`](tools/evaltool), pinned to a Sunbird commit), which gives the colors the theme sets in dark and light mode;
4. keeps the themes that set at least 4 of 12 key colors (backgrounds, text, icons, accent), and marks those that set 10 or more as a full palette;
   themes written with their own color names (ClearVision's `--main-color`, DiscordRecolor's `--accentcolor`, Neutron's `--themecolor1`…) are adapted by [`scripts/adapt.py`](scripts/adapt.py), which maps those colors to Sunbird's palette aliases and, for themes that showed a picture instead of solid backgrounds, generates backgrounds tinted with the theme's accent; the site marks these as *Adapted*;
5. writes the catalog and, for converted themes, a small `.theme.css` holding only the colors they resolve to.

Themes made for Phoenix are linked from their author's repository, so they keep their own layout rules and updates. Converted themes only carry colors: layout changes and background pictures don't translate to Phoenix.

## Build it yourself

You need Rust and Python 3.

```sh
cargo build --release --manifest-path tools/evaltool/Cargo.toml
GH_TOKEN=$(gh auth token) python3 scripts/build.py --out site
cd site && python3 -m http.server
```

A GitHub token is optional, but without one GitHub's rate limit stops the repository search early.

## For theme authors

Your themes stay yours: converted files credit you and link to your original. If you want a theme changed or taken down, [open an issue](https://github.com/NaySurGithub/phoenix-themes/issues), or add it to `exclude_files` in `sources.json` in a pull request. To get a Phoenix theme listed, add your repository to `repos` in `sources.json`.

## License

The code is under the [EUPL-1.2](LICENSE), the license of the Sunbird parser it builds on. Themes are under their authors' licenses. Not affiliated with Discord or Sunbird.
