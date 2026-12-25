import UIKit

/// Clears the badge after a long job without bringing the app back on screen. The app can only run for about 25 seconds
/// after it leaves the screen, so iOS holds one request to your PC for it and wakes the app when your PC answers: the job has ended.
final class JobWaiter: NSObject, URLSessionDownloadDelegate {
    static let shared = JobWaiter()
    private var handBack: (() -> Void)?

    private lazy var session: URLSession = {
        let configuration = URLSessionConfiguration.background(withIdentifier: "phone.jarvis.app.wait")
        configuration.isDiscretionary = false
        configuration.sessionSendsLaunchEvents = true
        configuration.timeoutIntervalForRequest = 300
        configuration.timeoutIntervalForResource = 600
        return URLSession(configuration: configuration, delegate: self, delegateQueue: .main)
    }()

    /// Call while the app is on screen: iOS puts off requests that were started in the background.
    func wait(for id: Int) {
        guard let request = PC.waitRequest(id) else { return }
        let session = session
        session.getAllTasks { tasks in
            tasks.forEach { $0.cancel() }
            session.downloadTask(with: request).resume()
        }
    }

    /// iOS woke or started the app because the answer came in.
    func woken(_ done: @escaping () -> Void) {
        handBack = done
        _ = session
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didFinishDownloadingTo location: URL) {}

    func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        if let error = error as? URLError, error.code == .cancelled { return }      // a newer job took over
        Task { @MainActor in
            await JarvisController.shared.jobEnded()
            self.finish()
        }
    }

    func urlSessionDidFinishEvents(forBackgroundURLSession session: URLSession) {
        Task { @MainActor in
            await JarvisController.shared.jobEnded()
            self.finish()
        }
    }

    @MainActor private func finish() {
        handBack?()
        handBack = nil
    }
}

final class AppDelegate: NSObject, UIApplicationDelegate {
    func application(_ application: UIApplication, handleEventsForBackgroundURLSession identifier: String,
                     completionHandler: @escaping () -> Void) {
        JobWaiter.shared.woken(completionHandler)
    }
}
