// Prints the text that the recognizer built into macOS (Apple's Vision framework) finds in one image,
// one line per piece of text, in the order Vision returns them.
// usage: apple-vision <image>
import Foundation
import ImageIO
import Vision

func fail(_ message: String, _ code: Int32) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(code)
}

let arguments = CommandLine.arguments
guard arguments.count == 2 else { fail("usage: apple-vision <image>", 2) }
let url = URL(fileURLWithPath: arguments[1])
guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { fail("cannot read the image", 1) }

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = true
request.recognitionLanguages = ["en-US"]
do {
    try VNImageRequestHandler(cgImage: image, options: [:]).perform([request])
} catch {
    fail("text recognition failed: \(error)", 1)
}
for observation in request.results ?? [] {
    if let best = observation.topCandidates(1).first {
        print(best.string)
    }
}
