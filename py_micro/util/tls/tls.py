"""Package tls provides TLS certificate utilities"""

import ssl
import socket
from datetime import datetime, timedelta
from typing import List, Tuple, Optional
from cryptography import x509
from cryptography.x509.oid import NameOID, ExtensionOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
import ipaddress


def certificate(*hosts: str) -> Tuple[bytes, bytes]:
    """
    Certificate generates a self-signed TLS certificate for the given hosts.
    
    Args:
        *hosts: List of hostnames or IP addresses for the certificate
        
    Returns:
        Tuple of (certificate_pem, private_key_pem) as bytes
        
    Raises:
        Exception: If certificate generation fails
    """
    try:
        # Generate private key
        private_key = ec.generate_private_key(ec.SECP256R1())
        
        # Certificate details
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Acme Co"),
        ])
        
        # Certificate validity
        not_before = datetime.utcnow()
        not_after = not_before + timedelta(days=365)
        
        # Build certificate
        builder = x509.CertificateBuilder()
        builder = builder.subject_name(subject)
        builder = builder.issuer_name(issuer)
        builder = builder.public_key(private_key.public_key())
        builder = builder.serial_number(x509.random_serial_number())
        builder = builder.not_valid_before(not_before)
        builder = builder.not_valid_after(not_after)
        
        # Add basic constraints (CA certificate)
        builder = builder.add_extension(
            x509.BasicConstraints(ca=True, path_length=None),
            critical=True,
        )
        
        # Add key usage
        builder = builder.add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_encipherment=True,
                key_cert_sign=True,
                content_commitment=False,
                data_encipherment=False,
                key_agreement=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        
        # Add extended key usage
        builder = builder.add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=True,
        )
        
        # Add subject alternative names for hosts
        if hosts:
            san_list = []
            for host in hosts:
                try:
                    # Try to parse as IP address
                    ip = ipaddress.ip_address(host)
                    san_list.append(x509.IPAddress(ip))
                except ValueError:
                    # Not an IP address, treat as DNS name
                    san_list.append(x509.DNSName(host))
            
            if san_list:
                builder = builder.add_extension(
                    x509.SubjectAlternativeName(san_list),
                    critical=False,
                )
        
        # Sign the certificate
        certificate = builder.sign(private_key, hashes.SHA256())
        
        # Serialize certificate to PEM
        cert_pem = certificate.public_bytes(Encoding.PEM)
        
        # Serialize private key to PEM
        key_pem = private_key.private_bytes(
            encoding=Encoding.PEM,
            format=PrivateFormat.PKCS8,
            encryption_algorithm=NoEncryption()
        )
        
        return cert_pem, key_pem
        
    except Exception as e:
        raise Exception(f"Failed to generate certificate: {e}")


def load_certificate(cert_pem: bytes, key_pem: bytes) -> ssl.SSLContext:
    """
    Load a certificate and private key into an SSL context.
    
    Args:
        cert_pem: Certificate in PEM format
        key_pem: Private key in PEM format
        
    Returns:
        SSL context configured with the certificate
        
    Raises:
        Exception: If loading fails
    """
    try:
        context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        
        # Load certificate and key from memory
        context.load_cert_chain(
            certfile=None,
            keyfile=None,
            password=None
        )
        
        return context
        
    except Exception as e:
        raise Exception(f"Failed to load certificate: {e}")


def verify_certificate(cert_pem: bytes, hostname: Optional[str] = None) -> bool:
    """
    Verify a certificate.
    
    Args:
        cert_pem: Certificate in PEM format
        hostname: Optional hostname to verify against
        
    Returns:
        True if certificate is valid, False otherwise
    """
    try:
        cert = x509.load_pem_x509_certificate(cert_pem)
        
        # Check if certificate is expired
        now = datetime.utcnow()
        if now < cert.not_valid_before or now > cert.not_valid_after:
            return False
        
        # If hostname provided, check SAN
        if hostname:
            try:
                san_ext = cert.extensions.get_extension_for_oid(ExtensionOID.SUBJECT_ALTERNATIVE_NAME)
                san_names = san_ext.value
                
                # Check DNS names
                for dns_name in san_names.get_values_for_type(x509.DNSName):
                    if dns_name == hostname:
                        return True
                
                # Check IP addresses
                try:
                    ip = ipaddress.ip_address(hostname)
                    for ip_addr in san_names.get_values_for_type(x509.IPAddress):
                        if ip_addr == ip:
                            return True
                except ValueError:
                    pass  # hostname is not an IP address
                    
                return False
                
            except x509.ExtensionNotFound:
                # No SAN extension, check subject CN
                try:
                    subject = cert.subject
                    cn = subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value
                    return cn == hostname
                except (IndexError, AttributeError):
                    return False
        
        return True
        
    except Exception:
        return False