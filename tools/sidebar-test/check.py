"""Exercise the actual visibility methods with scripted UIKit transitions on macOS."""
from pathlib import Path
import subprocess
import tempfile

src = Path("browser/Reynard/Client/Interface/Sidebar/SidebarViewController.swift").read_text()
def method(signature):
    start = src.index(signature)
    end = src.index("\n    }", start)
    return src[start:end+6]

code = """
import Foundation

final class UIWindowScene {}
enum UIScene {
    static let willDeactivateNotification = Notification.Name("deactivate")
    static let didEnterBackgroundNotification = Notification.Name("background")
    static let willEnterForegroundNotification = Notification.Name("foreground")
    static let didActivateNotification = Notification.Name("activate")
}
final class Window { var windowScene: UIWindowScene? = UIWindowScene() }
final class View {
    var window: Window? = Window()
    var pendingLayout: (() -> Void)?
    func layoutIfNeeded() { let callback = pendingLayout; pendingLayout = nil; callback?() }
    func endEditing(_ force: Bool) {}
}
enum UIView {
    static var animate = true
    static func performWithoutAnimation(_ work: () -> Void) {
        let prior = animate
        animate = false
        defer { animate = prior }
        work()
    }
}
final class Menu {
    var view = View()
    func refreshSidebarButton() {}
}
class UISplitViewController {
    enum DisplayMode { case secondaryOnly, oneBesideSecondary, oneOverSecondary, allVisible, primaryHidden }
    enum Column { case primary }
    enum SplitBehavior { case overlay, tile }
    var preferredSplitBehavior = SplitBehavior.tile
    var displayMode = DisplayMode.secondaryOnly
    var preferredDisplayMode = DisplayMode.secondaryOnly
}
final class Sidebar: UISplitViewController {
    var usesOverlaySplitBehavior = false
    var isCollapsed = false
    var viewIfLoaded: View? = View()
    let menuController = Menu(), menuNavigationController = Menu()
    var sidebarVisible = false
    var visibilityBeforeDeactivation: Bool?
    var animations = [Bool]()
    var scene: UIWindowScene { viewIfLoaded!.window!.windowScene! }
    func event(_ name: Notification.Name, from: UIWindowScene? = nil) {
        sceneStateDidChange(Notification(name: name, object: from ?? scene))
    }
    func hide(_ column: Column) { animations.append(UIView.animate); displayMode = .secondaryOnly }
    func show(_ column: Column) { animations.append(UIView.animate); displayMode = .oneBesideSecondary }
    func updateBrowserLayoutIfNeeded() {}
"""
for sig in ("func setVisible(", "func toggleVisibility()", "var isPrimaryDisplayed:",
            "func refreshVisibility()", "func sceneStateDidChange(", "func restoreSidebarIfNeeded(",
            "func splitViewController(\n", "func splitViewController(_ svc:", "func updateSplitBehavior("):
    code += method(sig) + "\n"
code += """
}
let stages = [UIScene.didEnterBackgroundNotification, UIScene.willEnterForegroundNotification, UIScene.didActivateNotification]
var cases = 0
for open in [false, true] {
    for mask in 0..<8 {
        for mode in [Sidebar.DisplayMode.oneOverSecondary, .oneBesideSecondary] {
            let s = Sidebar()
            s.setVisible(open)
            s.animations.removeAll()
            s.event(UIScene.willDeactivateNotification)
            for (i, name) in stages.enumerated() {
                if mask & (1 << i) != 0 {
                    s.displayMode = open ? .secondaryOnly : mode
                    s.splitViewController(s, willChangeTo: s.displayMode)
                    s.refreshVisibility()
                }
                precondition(s.sidebarVisible == open)
                s.event(name)
                if !open || i == 2 {
                    precondition(s.isPrimaryDisplayed == open)
                }
                precondition(s.animations.allSatisfy { !$0 })
            }
            precondition(s.visibilityBeforeDeactivation == nil)
            precondition(s.animations.count == (open ? (mask == 0 ? 0 : 1) : mask.nonzeroBitCount))
            s.toggleVisibility()
            precondition(s.sidebarVisible != open && s.animations.last == true)
            cases += 1
        }
    }
}
let a = Sidebar(), b = Sidebar()
b.setVisible(true)
a.event(UIScene.willDeactivateNotification, from: b.scene)
precondition(a.visibilityBeforeDeactivation == nil)
a.event(UIScene.willDeactivateNotification)
a.preferredDisplayMode = .oneBesideSecondary
a.usesOverlaySplitBehavior = true
a.updateSplitBehavior()
precondition(a.preferredSplitBehavior == .tile)
precondition(a.splitViewController(a, displayModeForExpandingToProposedDisplayMode: .oneBesideSecondary) == .secondaryOnly)
a.viewIfLoaded?.pendingLayout = { a.displayMode = .oneBesideSecondary }
a.event(UIScene.willEnterForegroundNotification, from: b.scene)
precondition(a.animations.isEmpty && a.visibilityBeforeDeactivation == false)
a.event(UIScene.willEnterForegroundNotification)
precondition(a.animations == [false] && a.preferredDisplayMode == .secondaryOnly)
a.setVisible(true)
precondition(a.preferredSplitBehavior == .overlay)
a.event(UIScene.didActivateNotification)
precondition(a.sidebarVisible && a.animations == [false, true])
a.event(UIScene.willDeactivateNotification)
a.displayMode = .secondaryOnly
a.isCollapsed = true
a.event(UIScene.didActivateNotification)
precondition(a.animations == [false, true] && a.visibilityBeforeDeactivation == nil)
let c = Sidebar()
c.event(UIScene.willDeactivateNotification)
c.viewIfLoaded = nil
c.event(UIScene.didActivateNotification, from: b.scene)
precondition(c.animations.isEmpty)
print("Passed", cases, "snapshot/foreground/activation sequences and expansion, layout, toggle, collapsed, and scene checks")
"""
with tempfile.TemporaryDirectory() as tmp:
    test = Path(tmp) / "check.swift"
    test.write_text(code)
    subprocess.run(["xcrun", "swift", str(test)], check=True)
