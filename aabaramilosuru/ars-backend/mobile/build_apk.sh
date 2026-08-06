#!/bin/bash
cd /home/roshan/Web_Projects/main/mobile
flutter build apk --release > /tmp/flutter_build.log 2>&1
echo "EXIT_CODE=$?" >> /tmp/flutter_build.log
