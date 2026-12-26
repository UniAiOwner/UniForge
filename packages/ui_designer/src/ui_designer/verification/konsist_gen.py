"""
Konsist Kotlin Architecture Test Generator.
Emits JUnit5 Konsist tests enforcing Clean Architecture layer boundaries,
UDF Presenter isolation from Compose UI, and Law-000 zero @Suppress invariants.
"""

from __future__ import annotations


def generate_konsist_architecture_test(package_root: str = "com.uniai.app") -> str:
    """Generates a Kotlin Konsist architecture test suite for CI enforcement."""
    return f"""package {package_root}.architecture

import com.lemonappdev.konsist.api.Konsist
import com.lemonappdev.konsist.api.ext.list.withNameEndingWith
import com.lemonappdev.konsist.api.verify.assertFalse
import com.lemonappdev.konsist.api.verify.assertTrue
import org.junit.jupiter.api.Test

class ArchitectureInvariantsKonsistTest {{

    @Test
    fun `presenters and viewmodels must not depend on compose ui`() {{
        Konsist
            .scopeFromProject()
            .classes()
            .withNameEndingWith("Presenter", "ViewModel")
            .assertFalse {{
                it.containingFile.imports.any {{ imp ->
                    imp.name.startsWith("androidx.compose")
                }}
            }}
    }}

    @Test
    fun `repositories must reside in data package and never import presentation`() {{
        Konsist
            .scopeFromProject()
            .classes()
            .withNameEndingWith("Repository", "RepositoryImpl")
            .assertTrue {{
                it.resideInPackage("..data..") &&
                    it.containingFile.imports.none {{ imp ->
                        imp.name.contains(".presentation.") || imp.name.contains(".ui.")
                    }}
            }}
    }}

    @Test
    fun `zero suppress annotations permitted under law 000`() {{
        Konsist
            .scopeFromProject()
            .files
            .assertFalse {{ file ->
                file.text.contains("@Suppress") || file.text.contains("@file:Suppress")
            }}
    }}
}}
"""
