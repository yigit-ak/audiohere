# Audio Here app

React Native Android app for Audio Here. It captures audio from the device microphone and streams it over the LAN (TCP control, UDP audio) to the Audio Here receiver on a Linux PC, which plays it into a virtual microphone source. Streaming runs in a native module.

The project is a work in progress and is not yet tested end to end on a real device.

For requirements, setup, build and test instructions, see the [root README](../README.md). The wire protocol is described in [docs/protocol.md](../docs/protocol.md).
