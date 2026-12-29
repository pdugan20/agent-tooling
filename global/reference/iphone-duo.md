# iPhone Duo and resizable windows

Read this only when its task comes up. If it disagrees with the working agreement in
`AGENTS.md`, the working agreement wins. A project's own rules win over this file too.

Last checked December 26, 2026 with Xcode 27.3 and the iOS 27.2 iPhone Duo simulator. Load
`swiftui-pro` and read its `references/resizability.md` for API detail. Use Apple's
`app-resizability` skill for UIKit code and for finding old screen, orientation and idiom checks.

## Facts to plan around

- The SDK decides the presentation. An iOS 26 SDK build runs in a centered iPhone-sized area. An iOS 27.0
  build fills most of the inner display. An iOS 27.1 or later build uses the full display and moves bars to
  the side. Moving the Xcode pin past 27.1 therefore ships a new layout to Duo owners.
- Apple requires Duo screenshots from April 2027 for apps built with the iOS 27.1 SDK or later. Submitting
  them also adds a Duo badge to the product page. Sizes are 1398 × 2034 (outer) and 2007 × 2853 (inner),
  in either orientation.
- The simulator's outer display is 466 × 678 points and its inner display is 669 × 951. Use these to pick
  test cases. Never put them in layout code.

| Pose | Width class | Height class | Bars |
| --- | --- | --- | --- |
| Closed, portrait | compact | regular | side |
| Closed, landscape | compact | compact | side |
| Open, landscape | regular | regular | side |
| Open, portrait | regular | regular | top and bottom |

- In Split View each app gets 469 × 669 points on an open Duo in landscape. The app on the left has its bars on its
  left edge and the app on the right has them on its right edge, so check both.
- The inner display ignores the app's supported orientations. A portrait-only app still opens in landscape.
- Side bars follow the camera when closed and sit on the outer edge in Split View, so either side can have
  the inset. They don't flip for right-to-left languages.
- Folding resizes the running app. It doesn't relaunch it.

## Design rules

1. Design two layouts, compact width and regular width. Don't design one for each pose.
2. Keep the same features and hierarchy in every pose. The inner display can show one more level, such as a
   list beside its detail.
3. Choose the container by the relationship between the views.
   - List and detail use `NavigationSplitView`.
   - Two parts of one screen, such as a player and its transcript, use `ArrangementView` with the split style.
   - Controls floating over content use `ArrangementView` with the overlay style.
   - A single column of text or controls gets a maximum readable width.
4. Keep navigation containers outside `ArrangementView`, and never put one inside a list or scroll view. It can
   hide its secondary view, so give that content another way in.
5. Keep grid columns off the fold. With side bars showing, content sits off-center, so an even number of columns
   doesn't line up with the fold by itself. When the phone is half open, read the active division region and put
   a gap there. Lists can scroll across the fold. Fixed controls should move away from it.
6. Make small adjustments when the device folds. Large rearrangements lose people's place.
7. A tabletop layout, with media on top and controls below, is optional. Add it after the basics work.

## Implementation rules

- Keep selection, navigation paths, drafts, playback and scroll position above any branch on size class. A
  view that gets replaced loses its state.
- Test for `== .regular`. Don't treat regular width as iPad, and don't use idiom or orientation for layout.
- Avoid breakpoints that need both a wide and a tall window. Open landscape is wide and only 669 points tall,
  so a check such as "at least 600 wide and 700 tall" fails in the pose people use most.
- Let backgrounds and hero art run under the side bar on both horizontal edges. Ignoring only the top safe area
  leaves a hard vertical edge beside the bar. Use `backgroundExtensionEffect()` for images, and keep text and
  controls inside the safe area.
- Trim artwork that fills its frame. On an open Duo, 16:9 art at full width can be taller than the header it sits
  in, and the extra showed as a bright strip under NextUp's show header.
- Position a hand-drawn logo or title from both the top and the leading safe area. NextUp's logo ignored the leading
  side, so it moved away from the content in the left half of Split View. Its top position only worked out for one
  iPhone's inset, so it also sat about 19 points low on every Duo screen we checked.
- Don't guess bar heights. Fixed tab bar allowances and keyboard-height math break when bars move to the side.
- Give grids a larger minimum tile at regular width. The minimum that suits a normal iPhone gave BookPlayer seven
  small covers a row on an open Duo.
- Collapse a split view to one column when the window is under about 700 points wide. An open Duo in portrait is
  669, where the system hides the list and can show an empty detail screen.
- To keep a grid off the fold, read `GeometryProxy.reservedRegions(kind: .division)` inside `onGeometryChange`. Use it
  only when the region is taller than it is wide, which means the fold is upright. Count the columns that fit before the
  fold and after it, give both sides one tile width, and make the gap at the fold as wide as the region. NextUp's
  Library went from a poster across the fold to three columns and two, with the gap from 456 to 495 points.
- For a page with two columns, end the first at the fold and start the second past it. Leave rows that scroll sideways
  alone, since people can move them.
- A paged `TabView` stops at the bottom safe area. With the bars on the side nothing covers the cut, so NextUp's
  Followers list ended 34 points early, in the middle of a row. `.ignoresSafeArea(.container, edges: .bottom)` alone
  shifts the rows, because the paging view adds the safe area back. Also set that view's
  `contentInsetAdjustmentBehavior` to `.never`, which needs SwiftUIIntrospect.
- Set row margins with `listRowInsets` in a paged list. The page that starts off screen lost its default margins, so
  photos touched the screen edge on a closed phone.
- Read size classes outside `ArrangementView`, because it gives each side its own. Don't use
  `splitArrangementAxis` to decide whether the second side is visible. It also reads horizontal on a closed Duo
  in landscape.
- Use system `TabView`, toolbars, sheets, menus and alerts, which already avoid the fold and cameras.
- Give every toolbar item a title and a symbol. Text-only items and custom views stay in a horizontal bar. When
  one button switches between text and a symbol, add `.axisBehavior(.horizontalOnly)` so it stays put.
- Check custom toolbar content on a closed phone. In NextUp's profile, a `.principal` title and a custom button didn't
  appear at all there.
- Mark the most important toolbar action with `visibilityPriority(.high)`. Put Close in `cancellationAction` and
  Done in `topBarPinnedTrailing`. Move a custom ellipsis menu into `ToolbarOverflowMenu`.
- Use `reservedRegions` for custom full-screen controls only. Use `onHingeChange` for effects and never for layout.
- The Duo layout APIs need iOS 27.1. Guard them and keep the existing layout as the fallback.

## Screen edges while scrolling

- The system blurs or fades content where a bar floats over it. Apple calls this the scroll edge effect. Standard bars
  get it for free, and Apple says to prefer the automatic style.
- Use it only under floating controls. Apple says it isn't decorative and doesn't work like a dark overlay.
- With the bars on the side, nothing floats at the bottom, so content runs to the physical edge and gets cut there with
  no fade. Apple TV does the same. Don't add a gradient.
- A cut above the physical edge, with empty background below it, is a bug. Look for a container that stops at the safe
  area.

## Player and reader screens

Apple uses Podcasts as its example of a split arrangement, with Now Playing beside the transcript. BookPlayer
and Pocket Casts ship the same idea.

- Closed or open in portrait, show the player alone and open chapters, notes or text from a button.
- Open in landscape, put the player on one side and the lists on the other. BookPlayer splits evenly at about
  433 points each. Pocket Casts gives the player 45%.
- Picking a chapter in the side panel jumps to it and keeps the panel open. In a sheet it closes the sheet.
- Half folded on a table, put the player above the fold and the lists below it. Detect this pose with an active
  division region that is wider than it is tall.
- Keep the button that opens the lists visible in every pose, since SwiftUI can't reliably tell whether the
  panel is showing.
- Folding must never restart playback or lose the reading position.
- A reader can show two columns with the gap on the fold.

## Show and title pages

- Run the artwork to both screen edges, under the side bar. Apple TV does this closed and open.
- Copy the rest of Apple TV's layout too, or the block looks squeezed into a corner. Its margin is about 32 points, its
  buttons fit their labels and sit in a row, and the cast fills the trailing side.
- Fade the bottom of the artwork to the page color. Light artwork otherwise makes the text hard to read and ends in a
  visible line. Apple TV darkens it too, but stops short of black, so a faint line remains.
- Rows that scroll sideways run under the side bar. Text, buttons and grids stay inside the safe area.
- When open, keep the title, summary and buttons in a compact block at the leading side. Apple TV does this, and
  its buttons stop growing with the screen.
- Fit more posters when open. Apple TV shows five across in a grid. Netflix shows about eight in a row.
- Artwork that stops at the side bar looks unfinished. Plex has this problem and its users complained about it.

## What shipping apps do

Checked December 24, 2026 from source code, pull requests, App Store release notes and Apple's talk. We haven't
run these apps on a Duo. For Apple TV, Netflix and Plex we looked at Duo screenshots.

| App | On an open Duo | How we know |
| --- | --- | --- |
| Apple Podcasts | Now Playing beside the transcript, and one column in portrait | Apple's talk |
| BookPlayer | Player beside chapters and bookmarks, lists below in the tabletop pose, settings as list and detail | Source |
| Pocket Casts | Player beside transcript, details, chapters and bookmarks, with more columns in Discover | Source and release notes |
| Apple TV | Full-width artwork with text at the leading side, five posters across | Screenshots |
| Netflix | Title page as a centered card, about eight posters in a row, controls below the video when half folded | Screenshots and Netflix |
| Plex | iPad layout that stops short of the side bar | User screenshots |
| Overcast | More room for transcripts, notes and chapters | Release notes |
| Prologue | Reader fills the width and keeps its place through folds | Release notes |
| Readwise Reader | Two columns with the gap on the fold | Release notes |
| Sequel | A separate title page layout for the inner display | Release notes |
| Callsheet | Independent windows | Release notes |

On that date Audible, Libby, Kindle, Hulu, Letterboxd and Trakt didn't mention Duo on their App Store pages.

These apps fixed the following Duo bugs after release, so check for them:

- A row button hidden under the side bar, or row padding lost on one side after a relaunch.
- Row swipes that stop working beside the side bar, and a downward swipe that opens Siri instead.
- An empty mini player, or a player on the wrong page, after folding with the full player open.
- A crash when a paywall appears during a fold.
- Lists that jump to another place when scrolling back up.
- Text that wraps in the middle of a word when open in portrait.
- Animations that miss their target tab once the tab bar is vertical.

## Testing

- Check both displays in both orientations, a partial fold, Split View on each side, a pinned video above the
  app, large text and a right-to-left language. Fold and unfold with a sheet open, text half typed and media
  playing.
- Change the pose with Device Hub's Closed, Partially Open, Open and Rotate buttons. Computer use can press them, but
  only while the Mac is unlocked. Nothing else we tried changes the pose on the iOS 27.2 simulator.
  - Setting `XCUIDevice.shared.hinge?.angle` fails the test with "Setting hinge angle is unsupported on this device".
  - Xcode's `hinge <degrees>` command answers "Device does not have a hinge".
  - `devicectl device orientation set` and `XCUIDevice.shared.orientation` don't rotate the open phone.
- To check an open layout while the Mac is locked, run the app in a resizable window. Leave the phone closed, open the
  screen you want, then run `xcrun devicectl device appResize start -d <device> --preferred-size 951x669`. Capture it with
  `simctl io <device> screenshot --display=5`. Stop the command to return the app to the closed screen.
  - The size and width class match the open phone, but the bars stay at the top and bottom. Check the side bar in the
    real pose.
  - Taps and drags don't reach that window. Navigate and scroll on the closed screen, then start the window. The app
    keeps its place.
  - A taller size, such as 951x1280, shows more of a long page in one picture.
- Scroll every screen to the bottom, closed and open. Checking the top missed shrunken posters lower on the page.
- Quitting Device Hub shuts the simulator down.
- Once the pose is set, a UI test can walk the app, even while the Mac is locked. Tap elements directly, and scroll with
  a coordinate drag inside the app window, because `swipeUp()` didn't scroll the inner display.
- A UI test can start Split View from an open Duo in landscape. Press at the bottom edge of the app window, drag slowly
  to the left or right side and hold for about a second. A velocity of 350 with a 1.2 second hold worked, and faster
  drags didn't. Split View stays on when the app relaunches, so skip the drag on the next run.
- XCTest screenshots are black while the phone is open, since they come from the outer display. Capture with
  `simctl io <device> screenshot` and `--display=3` for the inner display or `--display=1` for the outer one. The
  command hangs when that display is off.
- To reuse an installed build, point a small UI test project at the app's bundle ID. The app doesn't need rebuilding.
- The simulator can't prove hinge feel, heat, memory use or camera behavior. Check those on a real device before
  making claims about them.

## Known gaps

- A split view launched closed can keep an extra gap above its sidebar after opening. This is a developer report
  against the 27.2 simulator that we haven't reproduced.
- Apple hasn't given a way to make a bottom `safeAreaBar` follow one side of the fold.
- Only camera apps can show content on both displays at once.

## Sources

- [Duo Gallery](https://duogallery.io/) has real screenshots of apps closed, half folded and open. Start here for
  visual references.
- [Apple's apps on iPhone Duo](https://www.macrumors.com/2026/10/20/apple-apps-iphone-duo/) from MacRumors
- [Netflix on its Duo update](https://about.netflix.com/en/news/mobile-experience-that-moves-with-you)
- [Plex users on the side bar gap](https://forums.plex.tv/t/iphone-duo-fullscreen-unfolded-navbar/945043)
- [Designing for iPhone Duo](https://developer.apple.com/design/human-interface-guidelines/designing-for-iphone-duo)
- [Scroll views](https://developer.apple.com/design/human-interface-guidelines/scroll-views), for the scroll edge effect
- [Preparing your app for iPhone Duo](https://developer.apple.com/documentation/technologyoverviews/preparing-your-app-for-iphone-duo)
- [Three steps to make your app shine on iPhone Duo](https://developer.apple.com/iphone-duo/prepare/)
- [Adjusting bar behavior on iPhone Duo](https://developer.apple.com/documentation/technologyoverviews/adjusting-bar-behavior-on-iphone-duo)
- [Strike a pose with adaptive layouts](https://developer.apple.com/videos/play/tech-talks/111463/)
- [Screenshot specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/)
- [Forum answers from Apple engineers, collected by Anton Gubarenko](https://antongubarenko.substack.com/p/iphone-duo-swiftui-q-and-a-forums)
- [Pose iPhone Duo](https://support.apple.com/guide/iphone/pose-iphone-duo-iphv3p93k1bm/27/ios/27)
- BookPlayer pull requests for the [side panel](https://github.com/TortugaPower/BookPlayer/pull/1640),
  [tabletop pose](https://github.com/TortugaPower/BookPlayer/pull/1642),
  [settings split view](https://github.com/TortugaPower/BookPlayer/pull/1647) and
  [library grid](https://github.com/TortugaPower/BookPlayer/pull/1651). The code is GPL-3.0, so don't copy it.
- [Pocket Casts side-by-side player](https://github.com/Automattic/pocket-casts-ios/pull/5432) and its
  [changelog](https://github.com/Automattic/pocket-casts-ios/blob/HEAD/CHANGELOG.md)
- App Store pages for [Overcast](https://apps.apple.com/us/app/id888422857),
  [Prologue](https://apps.apple.com/us/app/id1459223267), [Reader](https://apps.apple.com/us/app/id1567599761),
  [Sequel](https://apps.apple.com/us/app/id1630746993) and [Callsheet](https://apps.apple.com/us/app/id1672356376)
- [Split view gap report](https://stackoverflow.com/questions/80015232/navigationsplitview-on-iphone-duo)
