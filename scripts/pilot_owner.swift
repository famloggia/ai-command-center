import Foundation
import LocalAuthentication

// The trusted launcher supplies the full scope. No credential enters this process.
guard CommandLine.arguments.count == 2 else { exit(1) }
let reason = CommandLine.arguments[1]
let context = LAContext()
context.touchIDAuthenticationAllowableReuseDuration = 0
guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) else { exit(1) }
context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason) { success, error in
    guard success && error == nil else { exit(1) }
    FileHandle.standardOutput.write(Data(reason.utf8))
    exit(0)
}
dispatchMain()
