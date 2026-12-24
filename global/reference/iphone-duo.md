# iPhone Duo and resizable windows

Read this only when its task comes up. If it disagrees with the working agreement in
`AGENTS.md`, the working agreement wins. A project's own rules win over this file too.

Last checked December 24, 2026 with Xcode 27.3 and the iOS 27.2 iPhone Duo simulator. Load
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
5. Prefer an even number of grid columns when the display can fold. Scrolling content can cross the fold.
   Fixed controls should move away from it.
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
- Don't guess bar heights. Fixed tab bar allowances and keyboard-height math break when bars move to the side.
- Use system `TabView`, toolbars, sheets, menus and alerts, which already avoid the fold and cameras.
- Give every toolbar item a title and a symbol. Text-only items and custom views stay in a horizontal bar. When
  one button switches between text and a symbol, add `.axisBehavior(.horizontalOnly)` so it stays put.
- Mark the most important toolbar action with `visibilityPriority(.high)`. Put Close in `cancellationAction` and
  Done in `topBarPinnedTrailing`. Move a custom ellipsis menu into `ToolbarOverflowMenu`.
- Use `reservedRegions` for custom full-screen controls only. Use `onHingeChange` for effects and never for layout.
- The Duo layout APIs need iOS 27.1. Guard them and keep the existing layout as the fallback.

## Player and reader screens

Apple uses Podcasts as its example of a split arrangement, with Now Playing beside the transcript.

- Closed, show the player alone and open chapters, notes or text from a button.
- Open in landscape, put the player on one side and chapters, notes or text on the other. Limit the split to the
  horizontal axis when a stacked version would be cramped.
- Partly folded, keep transport controls within one half and clear of the fold.
- Folding must never restart playback or lose the reading position.

## Testing

- Check both displays in both orientations, a partial fold, Split View on each side, a pinned video above the
  app, large text and a right-to-left language. Fold and unfold with a sheet open, text half typed and media
  playing.
- Device Hub has Closed, Partially Open and Open buttons that computer use can press. This worked on December 24.
- UI tests can set `XCUIDevice.shared.hinge?.angle`, in radians. The property is in the Xcode 27.3 SDK and hasn't
  been tried in our tests yet.
- Xcode's device interaction tool documents a `hinge <degrees>` command. It answered "Device does not have a
  hinge" on the Duo simulator, so use Device Hub until that changes.
- `simctl io <device> screenshot` needs `--display=1` for the outer display and `--display=3` for the inner one. The
  command hangs when that display is off.
- The simulator can't prove hinge feel, heat, memory use or camera behavior. Check those on a real device before
  making claims about them.

## Known gaps

- A split view launched closed can keep an extra gap above its sidebar after opening. This is a developer report
  against the 27.2 simulator that we haven't reproduced.
- Apple hasn't given a way to make a bottom `safeAreaBar` follow one side of the fold.
- Only camera apps can show content on both displays at once.

## Sources

- [Designing for iPhone Duo](https://developer.apple.com/design/human-interface-guidelines/designing-for-iphone-duo)
- [Preparing your app for iPhone Duo](https://developer.apple.com/documentation/technologyoverviews/preparing-your-app-for-iphone-duo)
- [Three steps to make your app shine on iPhone Duo](https://developer.apple.com/iphone-duo/prepare/)
- [Adjusting bar behavior on iPhone Duo](https://developer.apple.com/documentation/technologyoverviews/adjusting-bar-behavior-on-iphone-duo)
- [Strike a pose with adaptive layouts](https://developer.apple.com/videos/play/tech-talks/111463/)
- [Screenshot specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/)
- [Forum answers from Apple engineers, collected by Anton Gubarenko](https://antongubarenko.substack.com/p/iphone-duo-swiftui-q-and-a-forums)
- [Split view gap report](https://stackoverflow.com/questions/80015232/navigationsplitview-on-iphone-duo)
