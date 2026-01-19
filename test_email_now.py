# -*- coding: utf-8 -*-
"""
Quick test script with your Gmail credentials pre-configured
Run this to test email notifications immediately
"""
from email_notifier import EmailNotifier

def main():
    print("=" * 60)
    print("Testing Email Notification with Your Gmail Account")
    print("=" * 60)
    print()
    
    # Your Gmail configuration
    sender_email = "kaurharshdeep444@gmail.com"
    sender_password = "etro lbnq rtit gaai"
    recipient_email = "ramgopalrai566@gmail.com"
    
    print(f"📧 Sender: {sender_email}")
    print(f"📬 Recipient: {recipient_email}")
    print()
    
    # Create and configure notifier
    print("Configuring email notifier...")
    notifier = EmailNotifier()
    notifier.configure(
        sender_email=sender_email,
        sender_password=sender_password,
        recipient_email=recipient_email,
        enabled=True
    )
    
    print("✅ Configuration loaded")
    print()
    
    # Test email connection
    print("Sending test email...")
    print("Please wait...")
    print()
    
    success = notifier.test_email_connection()
    
    if success:
        print()
        print("=" * 60)
        print("✅ SUCCESS! Email Sent!")
        print("=" * 60)
        print(f"📧 Test email sent to: {recipient_email}")
        print()
        print("📬 Please check:")
        print("   1. Your inbox")
        print("   2. Spam/Junk folder (if not in inbox)")
        print()
        print("✅ Your email configuration is working correctly!")
        print("✅ Low stock alerts will now be sent automatically!")
        print()
        print("To test low stock alerts:")
        print("  1. Create products with low stock")
        print("  2. Call GET /alerts/low-stock API endpoint")
        print("  3. Or run: db.low_stock_alerts() in your code")
    else:
        print()
        print("=" * 60)
        print("❌ Email Test Failed")
        print("=" * 60)
        print("Please check:")
        print("1. Gmail address is correct")
        print("2. App Password is correct")
        print("3. 2-Step Verification is enabled in Google Account")
        print("4. Internet connection is working")
        print("5. Firewall isn't blocking SMTP port 587")
        print()
        print("See EMAIL_SETUP_GUIDE.md for troubleshooting.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nTest cancelled by user.")
    except Exception as e:
        print(f"\n\n❌ Error: {str(e)}")
        print("\nPlease check your configuration and try again.")

