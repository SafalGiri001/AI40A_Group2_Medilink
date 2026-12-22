"""BaseRoutes is the parent class for every route class.

Abstraction: subclasses only list their URL rules.
Inheritance: Blueprint and controller setup live here once.
Polymorphism: register_routes() calls each subclass's register().
"""

from abc import ABC, abstractmethod

from flask import Blueprint


class BaseRoutes(ABC):
    """Parent route class that owns a Blueprint and its controller."""

    blueprint_name = ""
    controller_class = None

    def __init__(self):
        if not self.blueprint_name or self.controller_class is None:
            raise ValueError(
                "Route classes must set blueprint_name and controller_class."
            )
        self.bp = Blueprint(self.blueprint_name, self.__class__.__module__)
        self.controller = self.controller_class()

    @abstractmethod
    def register(self):
        """Add this area's URL rules to the blueprint."""
