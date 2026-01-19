# -*- coding: utf-8 -*-
"""
Quick test script for email notification setup
Run this to test your Gmail configuration
"""
from email_notifier import EmailNotifier

def main():
    print("=" * 60)
    print("Email Notification Test Script")
    print("=" * 60)
    print()
    
    # Get email configuration from user
    print("Enter your Gmail configuration:")
    print()
    
    sender_email = input("Your Gmail address: ").strip()
    sender_password = input("Gmail App Password (16 characters): ").strip()
    recipient_email = input("Recipient email (can be same as sender): ").strip() or sender_email
    
    print()
    print("Configuring email notifier...")
    
    # Create and configure notifier
    notifier = EmailNotifier()
    notifier.configure(
        sender_email=sender_email,
        sender_password=sender_password,
        recipient_email=recipient_email,
        enabled=True
    )
    
    print(f"✅ Configuration saved")
    print(f"   Sender: {sender_email}")
    print(f"   Recipient: {recipient_email}")
    print()
    
    # Test email connection
    print("Sending test email...")
    print()
    
    success = notifier.test_email_connection()
    
    if success:
        print()
        print("=" * 60)
        print("✅ SUCCESS!")
        print("=" * 60)
        print(f"Test email sent to {recipient_email}")
        print("Check your inbox (and spam folder) to confirm receipt.")
        print()
        print("Your email configuration is working correctly!")
        print("Low stock alerts will now be sent automatically.")
    else:
        print()
        print("=" * 60)
        print("❌ FAILED")
        print("=" * 60)
        print("Please check:")
        print("1. Gmail address is correct")
        print("2. App Password is correct (not your regular password)")
        print("3. 2-Step Verification is enabled")
        print("4. Internet connection is working")
        print()
        print("See EMAIL_SETUP_GUIDE.md for detailed instructions.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nTest cancelled by user.")
    except Exception as e:
        print(f"\n\nError: {str(e)}")
        print("\nPlease check your configuration and try again.")

