from rest_framework import serializers
from .models import ConnectedAccount


class ConnectedAccountSerializer(serializers.ModelSerializer):
    """Serializer for ConnectedAccount model"""
    
    class Meta:
        model = ConnectedAccount
        fields = [
            'id',
            'platform',
            'page_id',
            'page_name',
            'instagram_id',
            'instagram_user_id',
            'instagram_username',
            'status',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def to_representation(self, instance):
        """Customize the serialized output"""
        data = super().to_representation(instance)
        # Don't expose access tokens or session IDs
        return data

