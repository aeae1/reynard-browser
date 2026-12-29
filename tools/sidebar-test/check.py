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

final class UIWindowScene {
    enum State { case foregroundActive, background }
    var activationState = State.foregroundActive
}
final class Window { var windowScene: UIWindowScene? = UIWindowScene() }
final class View { var window: Window? = Window() }
final class Menu { func refreshSidebarButton() {} }
final class Queue {
    static let main = Queue()
    var calls = [() -> Void]()
    func async(_ work: @escaping () -> Void) { calls.append(work) }
    func flush() { while !calls.isEmpty { calls.removeFirst()() } }
}
final class Sidebar {
    enum Mode { case secondaryOnly, oneBesideSecondary, oneOverSecondary, allVisible, primaryHidden }
    enum Column { case primary }
    var isCollapsed = false
    var displayMode = Mode.secondaryOnly
    var preferredDisplayMode = Mode.secondaryOnly
    var viewIfLoaded: View? = View()
    let menuController = Menu()
    var sidebarVisible = false
    var visibilityBeforeDeactivation: Bool?
    var commands: [Bool] = []
    var scene: UIWindowScene { viewIfLoaded!.window!.windowScene! }
    var event: Notification { Notification(name: Notification.Name("scene"), object: scene) }
    func hide(_ column: Column) { commands.append(false); displayMode = .secondaryOnly }
    func show(_ column: Column) { commands.append(true); displayMode = .oneBesideSecondary }
    func updateBrowserLayoutIfNeeded() {}
    func updateSplitBehavior() {}
"""
for sig in ("func setVisible(", "func toggleVisibility()", "var isPrimaryDisplayed:",
            "func refreshVisibility()", "func sceneDidActivate(", "func sceneWillDeactivate("):
    code += method(sig).replace("DispatchQueue.main", "Queue.main") + "\n"
code += """
}

for open in [false, true] {
    for mode in [Sidebar.Mode.secondaryOnly, .oneOverSecondary, .oneBesideSecondary] {
        let s = Sidebar()
        s.setVisible(open)
        s.commands.removeAll()
        s.sceneWillDeactivate(s.event)
        s.displayMode = mode
        s.refreshVisibility()
        s.sceneDidActivate(s.event)
        Queue.main.flush()
        precondition(s.sidebarVisible == open)
        precondition(s.commands == (open == (mode != .secondaryOnly) ? [] : [open]))
        s.toggleVisibility()
        precondition(s.sidebarVisible != open)
    }
}

let a = Sidebar(), b = Sidebar()
b.setVisible(true)
a.sceneWillDeactivate(b.event)
precondition(a.visibilityBeforeDeactivation == nil)
a.sceneWillDeactivate(a.event)
a.displayMode = .oneBesideSecondary
a.sceneDidActivate(b.event)
Queue.main.flush()
precondition(a.commands.isEmpty)
a.sceneDidActivate(a.event)
a.setVisible(true)
Queue.main.flush()
precondition(a.commands == [true])
a.sceneWillDeactivate(a.event)
a.displayMode = .secondaryOnly
a.sceneDidActivate(a.event)
a.scene.activationState = .background
Queue.main.flush()
precondition(a.commands == [true])
a.scene.activationState = .foregroundActive
a.sceneDidActivate(a.event)
Queue.main.flush()
precondition(a.commands == [true, true])
a.sceneWillDeactivate(a.event)
a.displayMode = .secondaryOnly
a.isCollapsed = true
a.sceneDidActivate(a.event)
Queue.main.flush()
precondition(a.commands == [true, true])
let c = Sidebar()
c.sceneWillDeactivate(c.event)
c.displayMode = .oneBesideSecondary
c.sceneDidActivate(c.event)
c.viewIfLoaded = nil
Queue.main.flush()
precondition(c.commands.isEmpty)
print("Sidebar transition checks passed")
"""
with tempfile.TemporaryDirectory() as tmp:
    test = Path(tmp) / "check.swift"
    test.write_text(code)
    subprocess.run(["xcrun", "swift", str(test)], check=True)
