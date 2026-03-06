from rest_framework import serializers
from .models import Business


class RegisterSerializer(serializers.Serializer):
    business_type = serializers.ChoiceField(choices=Business.BUSINESS_TYPE_CHOICES)
    business_name = serializers.CharField(max_length=255)
    email = serializers.EmailField()
    password = serializers.CharField(min_length=8, write_only=True)
    shopify_store_domain = serializers.CharField(
        max_length=255, required=False, default='', allow_blank=True,
    )

    def validate_email(self, value):
        if Business.objects.filter(email=value).exists():
            raise serializers.ValidationError("A business with this email already exists.")
        return value.lower()

    def validate(self, data):
        if data['business_type'] == 'ecommerce':
            domain = data.get('shopify_store_domain', '').strip()
            if not domain:
                raise serializers.ValidationError({
                    'shopify_store_domain': 'Shopify store domain is required for ecommerce businesses.',
                })
            if not domain.endswith('.myshopify.com'):
                domain = f"{domain}.myshopify.com"
            data['shopify_store_domain'] = domain
        else:
            data['shopify_store_domain'] = ''
        return data

    def create(self, validated_data):
        raw_password = validated_data.pop('password')
        business = Business(**validated_data)
        business.set_password(raw_password)
        business.save()
        return business


class LoginSerializer(serializers.Serializer):
    business_type = serializers.ChoiceField(choices=Business.BUSINESS_TYPE_CHOICES)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class BusinessSerializer(serializers.ModelSerializer):
    """Read-only serializer for returning business details."""

    class Meta:
        model = Business
        fields = [
            'id', 'session_id', 'business_type', 'business_name',
            'email', 'shopify_store_domain', 'is_active',
            'created_at', 'updated_at',
        ]
        read_only_fields = fields
