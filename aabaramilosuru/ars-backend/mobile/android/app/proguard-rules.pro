-dontwarn com.stripe.android.pushProvisioning.PushProvisioningActivity$g
-dontwarn com.stripe.android.pushProvisioning.PushProvisioningActivityStarter$Args
-dontwarn com.stripe.android.pushProvisioning.PushProvisioningActivityStarter$Error
-dontwarn com.stripe.android.pushProvisioning.PushProvisioningActivityStarter
-dontwarn com.stripe.android.pushProvisioning.PushProvisioningEphemeralKeyProvider
# Keep FFmpeg Kit native libraries
-keep class com.arthenica.** { *; }
-dontwarn com.arthenica.**
-keep class org.bytedeco.** { *; }
-dontwarn org.bytedeco.**

# Keep Stripe classes
-keep class com.stripe.** { *; }