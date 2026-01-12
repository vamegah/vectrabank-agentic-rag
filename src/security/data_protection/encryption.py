# Encryption
# src/security/data_protection/encryption.py
"""
Encryption utilities for data protection.
Supports symmetric and asymmetric encryption.
"""
import base64
import os
from typing import Any, Optional, Union
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding, hashes
from cryptography.hazmat.primitives.asymmetric import rsa, padding as asymmetric_padding
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
import secrets

from security.data_protection.data_masking import DataMasker
from security.data_protection.pii_detection import PIIDetector
from ..config import get_security_config


class EncryptionManager:
    """
    Encryption manager for VectraBank

    Supports:
    - AES-GCM symmetric encryption
    - AES-CBC symmetric encryption
    - RSA asymmetric encryption
    - Key derivation (PBKDF2)
    """

    def __init__(self, key: Optional[str] = None):
        self.config = get_security_config()
        self.key = key or self.config.encryption_key.get_secret_value()
        self.algorithm = self.config.encryption_algorithm

        # Validate key length based on algorithm
        self._validate_key()

    def _validate_key(self):
        """Validate encryption key length"""
        key_bytes = self.key.encode() if isinstance(self.key, str) else self.key

        if self.algorithm == "AES-GCM":
            if len(key_bytes) not in [16, 24, 32]:
                raise ValueError("AES key must be 16, 24, or 32 bytes")
        elif self.algorithm == "AES-CBC":
            if len(key_bytes) not in [16, 24, 32]:
                raise ValueError("AES key must be 16, 24, or 32 bytes")
        else:
            raise ValueError(f"Unsupported algorithm: {self.algorithm}")

    def encrypt(self, plaintext: Union[str, bytes], associated_data: Optional[bytes] = None) -> str:
        """
        Encrypt plaintext

        Args:
            plaintext: Text to encrypt
            associated_data: Additional authenticated data

        Returns:
            Base64-encoded encrypted data
        """
        if isinstance(plaintext, str):
            plaintext = plaintext.encode("utf-8")

        key_bytes = self.key.encode() if isinstance(self.key, str) else self.key

        if self.algorithm == "AES-GCM":
            return self._encrypt_aes_gcm(plaintext, key_bytes, associated_data)
        elif self.algorithm == "AES-CBC":
            return self._encrypt_aes_cbc(plaintext, key_bytes)
        else:
            raise ValueError(f"Unsupported algorithm: {self.algorithm}")

    def _encrypt_aes_gcm(
        self, plaintext: bytes, key: bytes, associated_data: Optional[bytes]
    ) -> str:
        """Encrypt using AES-GCM"""
        # Generate random nonce
        nonce = os.urandom(12)

        # Create cipher
        cipher = Cipher(algorithms.AES(key), modes.GCM(nonce), backend=default_backend())

        encryptor = cipher.encryptor()

        # Add associated data if provided
        if associated_data:
            encryptor.authenticate_additional_data(associated_data)

        # Encrypt
        ciphertext = encryptor.update(plaintext) + encryptor.finalize()

        # Combine nonce, ciphertext, and tag
        encrypted_data = nonce + ciphertext + encryptor.tag

        return base64.b64encode(encrypted_data).decode("utf-8")

    def _encrypt_aes_cbc(self, plaintext: bytes, key: bytes) -> str:
        """Encrypt using AES-CBC"""
        # Generate random IV
        iv = os.urandom(16)

        # Pad the plaintext
        padder = padding.PKCS7(algorithms.AES.block_size).padder()
        padded_data = padder.update(plaintext) + padder.finalize()

        # Create cipher
        cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())

        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(padded_data) + encryptor.finalize()

        # Combine IV and ciphertext
        encrypted_data = iv + ciphertext

        return base64.b64encode(encrypted_data).decode("utf-8")

    def decrypt(self, encrypted_data: str, associated_data: Optional[bytes] = None) -> str:
        """
        Decrypt encrypted data

        Args:
            encrypted_data: Base64-encoded encrypted data
            associated_data: Additional authenticated data (for GCM)

        Returns:
            Decrypted plaintext
        """
        encrypted_bytes = base64.b64decode(encrypted_data)
        key_bytes = self.key.encode() if isinstance(self.key, str) else self.key

        if self.algorithm == "AES-GCM":
            return self._decrypt_aes_gcm(encrypted_bytes, key_bytes, associated_data)
        elif self.algorithm == "AES-CBC":
            return self._decrypt_aes_cbc(encrypted_bytes, key_bytes)
        else:
            raise ValueError(f"Unsupported algorithm: {self.algorithm}")

    def _decrypt_aes_gcm(
        self, encrypted_bytes: bytes, key: bytes, associated_data: Optional[bytes]
    ) -> str:
        """Decrypt using AES-GCM"""
        # Extract nonce, ciphertext, and tag
        nonce = encrypted_bytes[:12]
        tag = encrypted_bytes[-16:]
        ciphertext = encrypted_bytes[12:-16]

        # Create cipher
        cipher = Cipher(algorithms.AES(key), modes.GCM(nonce, tag), backend=default_backend())

        decryptor = cipher.decryptor()

        # Add associated data if provided
        if associated_data:
            decryptor.authenticate_additional_data(associated_data)

        # Decrypt
        plaintext = decryptor.update(ciphertext) + decryptor.finalize()

        return plaintext.decode("utf-8")

    def _decrypt_aes_cbc(self, encrypted_bytes: bytes, key: bytes) -> str:
        """Decrypt using AES-CBC"""
        # Extract IV and ciphertext
        iv = encrypted_bytes[:16]
        ciphertext = encrypted_bytes[16:]

        # Create cipher
        cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())

        decryptor = cipher.decryptor()
        padded_plaintext = decryptor.update(ciphertext) + decryptor.finalize()

        # Unpad
        unpadder = padding.PKCS7(algorithms.AES.block_size).unpadder()
        plaintext = unpadder.update(padded_plaintext) + unpadder.finalize()

        return plaintext.decode("utf-8")

    @staticmethod
    def generate_key(algorithm: str = "AES-GCM", key_size: int = 256) -> bytes:
        """
        Generate encryption key

        Args:
            algorithm: Encryption algorithm
            key_size: Key size in bits

        Returns:
            Generated key
        """
        if algorithm.startswith("AES"):
            if key_size == 128:
                return secrets.token_bytes(16)
            elif key_size == 192:
                return secrets.token_bytes(24)
            elif key_size == 256:
                return secrets.token_bytes(32)
            else:
                raise ValueError("Invalid key size for AES")
        else:
            raise ValueError(f"Unsupported algorithm: {algorithm}")

    @staticmethod
    def derive_key(
        password: str, salt: Optional[bytes] = None, iterations: int = 100000, key_length: int = 32
    ) -> bytes:
        """
        Derive key from password using PBKDF2

        Args:
            password: Password string
            salt: Salt bytes (random if not provided)
            iterations: Number of iterations
            key_length: Length of derived key in bytes

        Returns:
            Derived key and salt
        """
        if salt is None:
            salt = os.urandom(16)

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=key_length,
            salt=salt,
            iterations=iterations,
            backend=default_backend(),
        )

        key = kdf.derive(password.encode())
        return key, salt


class RSAEncryption:
    """RSA asymmetric encryption utilities"""

    @staticmethod
    def generate_key_pair(key_size: int = 2048) -> tuple:
        """
        Generate RSA key pair

        Args:
            key_size: Key size in bits

        Returns:
            Tuple of (private_key, public_key)
        """
        private_key = rsa.generate_private_key(
            public_exponent=65537, key_size=key_size, backend=default_backend()
        )

        public_key = private_key.public_key()

        return private_key, public_key

    @staticmethod
    def encrypt_with_public_key(plaintext: Union[str, bytes], public_key: rsa.RSAPublicKey) -> str:
        """
        Encrypt with RSA public key

        Args:
            plaintext: Text to encrypt
            public_key: RSA public key

        Returns:
            Base64-encoded encrypted data
        """
        if isinstance(plaintext, str):
            plaintext = plaintext.encode("utf-8")

        # RSA encryption has size limits, so we encrypt a symmetric key
        # In production, use hybrid encryption

        # Generate random AES key
        aes_key = secrets.token_bytes(32)

        # Encrypt the data with AES
        encryption_mgr = EncryptionManager(aes_key)
        encrypted_data = encryption_mgr.encrypt(plaintext)

        # Encrypt the AES key with RSA
        encrypted_key = public_key.encrypt(
            aes_key,
            asymmetric_padding.OAEP(
                mgf=asymmetric_padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )

        # Combine encrypted key and data
        combined = encrypted_key + encrypted_data.encode()

        return base64.b64encode(combined).decode("utf-8")

    @staticmethod
    def decrypt_with_private_key(encrypted_data: str, private_key: rsa.RSAPrivateKey) -> str:
        """
        Decrypt with RSA private key

        Args:
            encrypted_data: Base64-encoded encrypted data
            private_key: RSA private key

        Returns:
            Decrypted plaintext
        """
        data_bytes = base64.b64decode(encrypted_data)

        # RSA key size determines encrypted key size
        key_size = private_key.key_size // 8

        # Extract encrypted key and data
        encrypted_key = data_bytes[:key_size]
        encrypted_data = data_bytes[key_size:].decode("utf-8")

        # Decrypt the AES key
        aes_key = private_key.decrypt(
            encrypted_key,
            asymmetric_padding.OAEP(
                mgf=asymmetric_padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )

        # Decrypt the data with AES
        encryption_mgr = EncryptionManager(aes_key)
        return encryption_mgr.decrypt(encrypted_data)

    @staticmethod
    def serialize_public_key(public_key: rsa.RSAPublicKey) -> str:
        """Serialize public key to PEM format"""
        return public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")

    @staticmethod
    def serialize_private_key(
        private_key: rsa.RSAPrivateKey, password: Optional[str] = None
    ) -> str:
        """Serialize private key to PEM format"""
        encryption_algorithm = serialization.NoEncryption()

        if password:
            encryption_algorithm = serialization.BestAvailableEncryption(password.encode())

        return private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=encryption_algorithm,
        ).decode("utf-8")


class DataProtectionManager:
    """Unified data protection manager"""

    def __init__(self):
        self.config = get_security_config()
        self.pii_detector = PIIDetector()
        self.data_masker = DataMasker()
        self.encryption_mgr = EncryptionManager()

    def protect_data(self, data: Any, protection_level: str = "standard") -> Any:
        """
        Apply data protection based on protection level

        Args:
            data: Data to protect
            protection_level: Protection level (minimal, standard, maximum)

        Returns:
            Protected data
        """
        if protection_level == "minimal":
            # Only detect PII, don't mask
            pii_report = self.pii_detector.create_pii_report(data)
            return {"data": data, "pii_report": pii_report, "protected": False}

        elif protection_level == "standard":
            # Mask detected PII
            masked_data = self.data_masker.mask_structure(data)
            pii_report = self.pii_detector.create_pii_report(data)

            return {"data": masked_data, "pii_report": pii_report, "protected": True}

        elif protection_level == "maximum":
            # Encrypt sensitive fields
            protected_data = self._encrypt_sensitive_fields(data)
            pii_report = self.pii_detector.create_pii_report(data)

            return {
                "data": protected_data,
                "pii_report": pii_report,
                "protected": True,
                "encrypted": True,
            }

        else:
            raise ValueError(f"Unknown protection level: {protection_level}")

    def _encrypt_sensitive_fields(self, data: Any) -> Any:
        """Encrypt sensitive fields in data"""
        if isinstance(data, dict):
            encrypted_dict = {}
            for key, value in data.items():
                key_lower = key.lower()

                # Check if this is a sensitive field
                is_sensitive = any(
                    keyword in key_lower
                    for keywords in self.pii_detector.context_keywords.values()
                    for keyword in keywords
                )

                if is_sensitive and isinstance(value, str):
                    encrypted_dict[key] = self.encryption_mgr.encrypt(value)
                elif isinstance(value, (dict, list)):
                    encrypted_dict[key] = self._encrypt_sensitive_fields(value)
                else:
                    encrypted_dict[key] = value

            return encrypted_dict

        elif isinstance(data, list):
            return [self._encrypt_sensitive_fields(item) for item in data]

        else:
            return data
