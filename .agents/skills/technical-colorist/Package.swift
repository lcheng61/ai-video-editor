// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "technical-colorist",
    platforms: [
        .macOS(.v14)
    ],
    targets: [
        .executableTarget(
            name: "Compare"
        )
    ]
)
