import SwiftUI
import WebKit

@main struct JESCompanionApp: App {
    var body: some Scene { WindowGroup { CompanionView() } }
}
struct CompanionView: View {
    @State private var address = ""
    @State private var origin: URL?
    @State private var error = ""
    var body: some View {
        VStack {
            if let server = origin {
                Button("Disconnect / change server") { origin = nil; address = "" }.padding()
                SecureWebView(origin: server).id(server)
            } else {
                Text("JES AI").font(.largeTitle.bold())
                Text("Connect to your secure JES server")
                TextField("https://jes.example.org", text: $address).textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL).textFieldStyle(.roundedBorder)
                Button("Connect") { connect() }.buttonStyle(.borderedProminent)
                Text(error).foregroundColor(.red)
            }
        }.padding()
    }
    func connect() {
        guard var u = URLComponents(string: address.trimmingCharacters(in: .whitespacesAndNewlines)), u.scheme?.lowercased() == "https", let host = u.host, !host.isEmpty, u.user == nil, u.password == nil, u.query == nil, u.fragment == nil, u.path.isEmpty || u.path == "/" else { error = "Enter an HTTPS server origin only."; return }
        u.path = ""; u.scheme = "https"; guard let result = u.url else { error = "Invalid server address."; return }; origin = result; error = ""
    }
}
struct SecureWebView: UIViewRepresentable {
    let origin: URL
    func makeCoordinator() -> Coordinator { Coordinator(origin: origin) }
    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration(); config.websiteDataStore = .nonPersistent()
        let web = WKWebView(frame: .zero, configuration: config)
        web.navigationDelegate = context.coordinator; web.uiDelegate = context.coordinator
        web.load(URLRequest(url: origin.appendingPathComponent("static/companion/index.html"))); return web
    }
    func updateUIView(_ uiView: WKWebView, context: Context) {}
    static func dismantleUIView(_ uiView: WKWebView, coordinator: Coordinator) { uiView.stopLoading(); uiView.navigationDelegate = nil; uiView.uiDelegate = nil }
    class Coordinator: NSObject, WKNavigationDelegate, WKUIDelegate {
        let origin: URL
        init(origin: URL) { self.origin = origin }
        func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            guard let u = navigationAction.request.url, u.scheme?.lowercased() == "https", u.host?.lowercased() == origin.host?.lowercased(), (u.port ?? 443) == (origin.port ?? 443), u.user == nil, u.password == nil, navigationAction.targetFrame != nil else { decisionHandler(.cancel); return }
            decisionHandler(.allow)
        }
        @available(iOS 15.0, *)
        func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin, initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) { decisionHandler(.deny) }
    }
}
