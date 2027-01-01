import Foundation
import LocalAuthentication

func stop(_ error: Error?, fallback: Int32) -> Never {
    guard let failure = error as? LAError else { exit(fallback) }
    switch failure.code {
    case .userCancel: exit(21)
    case .systemCancel, .appCancel: exit(22)
    case .authenticationFailed: exit(23)
    case .notInteractive: exit(24)
    case .biometryLockout: exit(25)
    default: exit(fallback)
    }
}

guard CommandLine.arguments.count == 2 else { exit(1) }
let reason = CommandLine.arguments[1]
let context = LAContext()
context.touchIDAuthenticationAllowableReuseDuration = 0
var problem: NSError?
guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: &problem) else {
    stop(problem, fallback: 20)
}
if reason == "--availability" {
    FileHandle.standardOutput.write(Data(reason.utf8))
    exit(0)
}
context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason) { success, error in
    guard success && error == nil else { stop(error, fallback: 26) }
    FileHandle.standardOutput.write(Data(reason.utf8))
    exit(0)
}
dispatchMain()
