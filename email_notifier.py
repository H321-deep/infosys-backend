# -*- coding: utf-8 -*-
"""
Email Notification Module for Low Stock Alerts
Configure Gmail SMTP settings for testing
"""
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Dict
from datetime import datetime

class EmailNotifier:
    def __init__(self):
        # Gmail SMTP Configuration
        # For testing, you can use your Gmail account
        self.smtp_server = "smtp.gmail.com"
        self.smtp_port = 587
        
        # Email Configuration - CONFIGURED FOR TESTING
        self.sender_email = "kaurharshdeep444@gmail.com"  # Your Gmail address
        self.sender_password = "etro lbnq rtit gaai"  # Gmail App Password
        self.recipient_email = "ramgopalrai566@gmail.com"  # Where to send alerts
        
        # Enable/disable email notifications
        self.enabled = True  # Email notifications enabled
        
        logging.info("EmailNotifier initialized")
    
    def configure(self, sender_email: str, sender_password: str, recipient_email: str, enabled: bool = True):
        """
        Configure email settings
        
        Args:
            sender_email: Your Gmail address
            sender_password: Gmail App Password (see setup instructions)
            recipient_email: Email address to receive alerts
            enabled: Enable/disable email notifications
        """
        self.sender_email = sender_email
        self.sender_password = sender_password
        self.recipient_email = recipient_email
        self.enabled = enabled
        logging.info(f"Email notifications {'enabled' if enabled else 'disabled'}")
    
    def send_low_stock_alert(self, products: List[Dict]) -> bool:
        """
        Send email notification for low stock products
        
        Args:
            products: List of product dictionaries with low stock
            
        Returns:
            bool: True if email sent successfully, False otherwise
        """
        if not self.enabled:
            logging.info("Email notifications are disabled")
            return False
        
        if not products:
            logging.info("No low stock products to notify")
            return False
        
        # Filter to only include products that are actually below threshold
        filtered_products = []
        for product in products:
            stock_level = product.get("stockLevel", product.get("quantity", 0))
            min_threshold = product.get("minStockThreshold", product.get("minthreshold", product.get("minThreshold", 0)))
            
            # Only include products where stockLevel <= minStockThreshold
            if stock_level <= min_threshold:
                filtered_products.append(product)
        
        if not filtered_products:
            logging.info("No products below threshold to notify")
            return False
        
        products = filtered_products  # Use filtered list
        
        try:
            # Create email message
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = self.recipient_email
            msg['Subject'] = f"Low Stock Alert - {len(products)} Product(s) Need Attention"
            
            # Create email body
            body = self._create_email_body(products)
            msg.attach(MIMEText(body, 'html'))
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
            
            logging.info(f"Low stock alert email sent successfully to {self.recipient_email}")
            print(f"✅ Email notification sent to {self.recipient_email}")
            return True
            
        except smtplib.SMTPAuthenticationError:
            error_msg = "SMTP Authentication failed. Check your email and app password."
            logging.error(error_msg)
            print(f"❌ {error_msg}")
            return False
        except smtplib.SMTPException as e:
            error_msg = f"SMTP error occurred: {str(e)}"
            logging.error(error_msg)
            print(f"❌ {error_msg}")
            return False
        except Exception as e:
            error_msg = f"Failed to send email: {str(e)}"
            logging.error(error_msg)
            print(f"❌ {error_msg}")
            return False
    
    def _create_email_body(self, products: List[Dict]) -> str:
        """Create HTML email body with product details"""
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; }}
                h2 {{ color: #d32f2f; }}
                table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
                th {{ background-color: #f44336; color: white; }}
                tr:nth-child(even) {{ background-color: #f2f2f2; }}
                .alert {{ background-color: #fff3cd; padding: 15px; border-left: 4px solid #ffc107; }}
            </style>
        </head>
        <body>
            <div class="alert">
                <h2>⚠️ Low Stock Alert</h2>
                <p>You have <strong>{len(products)}</strong> product(s) with low stock levels that need attention.</p>
                <p><strong>Alert Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>
            
            <h3>Low Stock Products:</h3>
            <table>
                <tr>
                    <th>SKU</th>
                    <th>Product Name</th>
                    <th>Category</th>
                    <th>Current Stock</th>
                    <th>Minimum Threshold</th>
                    <th>Unit Price</th>
                    <th>Status</th>
                </tr>
        """
        
        for product in products:
            sku = product.get("sku", product.get("productCode", "N/A"))
            name = product.get("name", "N/A")
            category = product.get("category", "N/A")
            stock_level = product.get("stockLevel", product.get("quantity", 0))
            min_threshold = product.get("minStockThreshold", product.get("minthreshold", product.get("minThreshold", 0)))
            unit_price = product.get("unitPrice", product.get("price", 0))
            
            # Determine status based on stock level vs threshold
            if stock_level == 0:
                status = "CRITICAL"
            elif stock_level <= min_threshold:
                status = "LOW"
            else:
                # Skip products that are not below threshold (shouldn't happen after filtering, but just in case)
                continue
            
            html += f"""
                <tr>
                    <td>{sku}</td>
                    <td>{name}</td>
                    <td>{category}</td>
                    <td><strong style="color: {'red' if stock_level == 0 else 'orange'}">{stock_level}</strong></td>
                    <td>{min_threshold}</td>
                    <td>${unit_price:.2f}</td>
                    <td><strong style="color: {'red' if stock_level == 0 else 'orange'}">{status}</strong></td>
                </tr>
            """
        
        html += """
            </table>
            
            <p style="margin-top: 20px; color: #666;">
                Please review these products and consider restocking to avoid stockouts.
            </p>
            
            <hr>
            <p style="color: #999; font-size: 12px;">
                This is an automated alert from Smart Inventory Management System.
            </p>
        </body>
        </html>
        """
        
        return html
    
    def test_email_connection(self) -> bool:
        """
        Test email configuration by sending a test email
        
        Returns:
            bool: True if test email sent successfully
        """
        if not self.enabled:
            print("❌ Email notifications are disabled. Enable them first.")
            return False
        
        try:
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = self.recipient_email
            msg['Subject'] = "Test Email - Smart Inventory Management System"
            
            body = """
            <html>
            <body>
                <h2>✅ Email Configuration Test</h2>
                <p>This is a test email from your Smart Inventory Management System.</p>
                <p>If you received this email, your email configuration is working correctly!</p>
                <p><strong>Test Time:</strong> {}</p>
            </body>
            </html>
            """.format(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            
            msg.attach(MIMEText(body, 'html'))
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
            
            print(f"✅ Test email sent successfully to {self.recipient_email}")
            print("   Check your inbox (and spam folder) to confirm receipt.")
            return True
            
        except Exception as e:
            print(f"❌ Test email failed: {str(e)}")
            return False

